from __future__ import annotations

from dataclasses import asdict
import json
import math
from pathlib import Path
import shutil
import uuid

from app.models import DocumentChunk, SearchMatch


class QdrantVectorStore:
    """Persistent local Qdrant store with snapshot fallback for read-only access."""

    def __init__(self, local_path: Path, collection_name: str) -> None:
        try:
            from qdrant_client import QdrantClient
        except ImportError as exc:  # pragma: no cover - guarded by installation step
            raise RuntimeError(
                "Qdrant client is not installed. Install qdrant-client first."
            ) from exc

        self.local_path = local_path
        self.collection_name = collection_name
        self.snapshot_path = self.local_path.parent / "chunk_index.json"
        self._models = self._load_models()
        self.local_path.mkdir(parents=True, exist_ok=True)

        self._client_cls = QdrantClient
        self._client = None
        self._client_error: str | None = None
        self._open_client()

    def close(self) -> None:
        if self._client is not None and hasattr(self._client, "close"):
            self._client.close()
        self._client = None

    def reset(self, vector_size: int) -> None:
        client = self._require_client_for_write()
        if hasattr(client, "close"):
            client.close()
        self._client = None

        if self.local_path.exists():
            shutil.rmtree(self.local_path)
        self.local_path.mkdir(parents=True, exist_ok=True)

        self._client = self._client_cls(path=str(self.local_path))
        self._client.create_collection(
            collection_name=self.collection_name,
            vectors_config=self._models.VectorParams(
                size=vector_size,
                distance=self._models.Distance.COSINE,
            ),
            on_disk_payload=True,
        )

    def upsert(self, chunks: list[DocumentChunk], embeddings: list[list[float]]) -> None:
        if len(chunks) != len(embeddings):
            raise ValueError("chunks and embeddings length mismatch")

        client = self._require_client_for_write()
        if not chunks:
            self._write_snapshot([], [])
            return

        points = [
            self._models.PointStruct(
                id=self._to_point_id(chunk.chunk_id),
                vector=embedding,
                payload=asdict(chunk),
            )
            for chunk, embedding in zip(chunks, embeddings)
        ]
        client.upsert(
            collection_name=self.collection_name,
            points=points,
            wait=True,
        )
        self._write_snapshot(chunks, embeddings)

    def search(
        self,
        query_embedding: list[float],
        limit: int = 5,
        score_threshold: float | None = None,
    ) -> list[SearchMatch]:
        if self._client is not None and self._client.collection_exists(self.collection_name):
            response = self._client.query_points(
                collection_name=self.collection_name,
                query=query_embedding,
                limit=limit,
                with_payload=True,
                score_threshold=score_threshold,
            )
            matches: list[SearchMatch] = []
            for point in response.points:
                payload = point.payload or {}
                try:
                    chunk = DocumentChunk(**payload)
                except TypeError:
                    continue
                matches.append(SearchMatch(chunk=chunk, score=float(point.score)))
            return matches

        snapshot_entries = self._read_snapshot_entries()
        if not snapshot_entries:
            return []

        valid_entries = [
            entry
            for entry in snapshot_entries
            if isinstance(entry.get("embedding"), list)
            and len(entry["embedding"]) == len(query_embedding)
        ]
        if not valid_entries:
            return []

        scored_matches: list[SearchMatch] = []
        for entry in valid_entries:
            payload = entry.get("chunk") or {}
            try:
                chunk = DocumentChunk(**payload)
            except TypeError:
                continue
            score = self._cosine_similarity(query_embedding, entry["embedding"])
            if score_threshold is not None and score < score_threshold:
                continue
            scored_matches.append(SearchMatch(chunk=chunk, score=score))

        scored_matches.sort(key=lambda item: item.score, reverse=True)
        return scored_matches[:limit]

    def has_collection(self) -> bool:
        if self._client is not None and self._client.collection_exists(self.collection_name):
            return True
        return bool(self._read_snapshot_entries())

    def count_points(self) -> int:
        if self._client is not None and self._client.collection_exists(self.collection_name):
            response = self._client.count(
                collection_name=self.collection_name,
                exact=True,
            )
            return int(response.count)
        return len(self._read_snapshot_entries())

    def load_chunks(self) -> list[DocumentChunk]:
        if self._client is not None and self._client.collection_exists(self.collection_name):
            chunks: list[DocumentChunk] = []
            offset = None
            while True:
                records, next_offset = self._client.scroll(
                    collection_name=self.collection_name,
                    limit=128,
                    offset=offset,
                    with_payload=True,
                    with_vectors=False,
                )
                for record in records:
                    payload = record.payload or {}
                    try:
                        chunks.append(DocumentChunk(**payload))
                    except TypeError:
                        continue
                if not next_offset:
                    break
                offset = next_offset
            return chunks

        snapshot_entries = self._read_snapshot_entries()
        chunks: list[DocumentChunk] = []
        for entry in snapshot_entries:
            payload = entry.get("chunk") or {}
            try:
                chunks.append(DocumentChunk(**payload))
            except TypeError:
                continue
        return chunks

    def _open_client(self) -> None:
        try:
            self._client = self._client_cls(path=str(self.local_path))
            self._client_error = None
        except RuntimeError as exc:
            if not self._is_locked_error(exc):
                raise
            self._client = None
            self._client_error = str(exc)

    def _require_client_for_write(self):
        if self._client is None:
            self._open_client()
        if self._client is None:
            detail = ""
            if self._client_error:
                detail = f" detail={self._client_error}"
            raise RuntimeError(
                "Qdrant local store is currently busy, so write operations cannot proceed."
                " Close other processes using this vector store and retry."
                f"{detail}"
            )
        return self._client

    def _write_snapshot(
        self, chunks: list[DocumentChunk], embeddings: list[list[float]]
    ) -> None:
        payload = [
            {
                "chunk": asdict(chunk),
                "embedding": embedding,
            }
            for chunk, embedding in zip(chunks, embeddings)
        ]
        self.snapshot_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def _read_snapshot_entries(self) -> list[dict]:
        if not self.snapshot_path.exists():
            return []
        try:
            payload = json.loads(self.snapshot_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return []
        return payload if isinstance(payload, list) else []

    def _load_models(self):
        from qdrant_client import models

        return models

    def _to_point_id(self, chunk_id: str) -> str:
        return str(uuid.uuid5(uuid.NAMESPACE_URL, chunk_id))

    def _is_locked_error(self, exc: RuntimeError) -> bool:
        message = str(exc).lower()
        return "already accessed by another instance" in message or "storage folder" in message

    def _cosine_similarity(
        self, left_vector: list[float], right_vector: list[float]
    ) -> float:
        dot_product = sum(left * right for left, right in zip(left_vector, right_vector))
        left_norm = math.sqrt(sum(value * value for value in left_vector))
        right_norm = math.sqrt(sum(value * value for value in right_vector))
        if left_norm == 0 or right_norm == 0:
            return 0.0
        return dot_product / (left_norm * right_norm)

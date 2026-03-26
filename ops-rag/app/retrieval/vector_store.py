from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
import shutil
import uuid

from app.models import DocumentChunk, SearchMatch


class QdrantVectorStore:
    """Local persistent Qdrant store for dense vector retrieval."""

    def __init__(self, local_path: Path, collection_name: str) -> None:
        try:
            from qdrant_client import QdrantClient
        except ImportError as exc:  # pragma: no cover - guarded by installation step
            raise RuntimeError(
                "Qdrant client is not installed. Install qdrant-client first."
            ) from exc

        self.local_path = local_path
        self.collection_name = collection_name
        self._models = self._load_models()
        self.local_path.mkdir(parents=True, exist_ok=True)
        self._client = QdrantClient(path=str(local_path))

    def reset(self, vector_size: int) -> None:
        if hasattr(self._client, "close"):
            self._client.close()
        if self.local_path.exists():
            shutil.rmtree(self.local_path)
        self.local_path.mkdir(parents=True, exist_ok=True)
        from qdrant_client import QdrantClient

        self._client = QdrantClient(path=str(self.local_path))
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
        if not chunks:
            return

        points = [
            self._models.PointStruct(
                id=self._to_point_id(chunk.chunk_id),
                vector=embedding,
                payload=asdict(chunk),
            )
            for chunk, embedding in zip(chunks, embeddings)
        ]
        self._client.upsert(
            collection_name=self.collection_name,
            points=points,
            wait=True,
        )

    def search(
        self,
        query_embedding: list[float],
        limit: int = 5,
        score_threshold: float | None = None,
    ) -> list[SearchMatch]:
        if not self._client.collection_exists(self.collection_name):
            return []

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
            matches.append(SearchMatch(chunk=chunk, score=point.score))
        return matches

    def has_collection(self) -> bool:
        return self._client.collection_exists(self.collection_name)

    def count_points(self) -> int:
        if not self.has_collection():
            return 0
        response = self._client.count(
            collection_name=self.collection_name,
            exact=True,
        )
        return int(response.count)

    def _load_models(self):
        from qdrant_client import models

        return models

    def _to_point_id(self, chunk_id: str) -> str:
        return str(uuid.uuid5(uuid.NAMESPACE_URL, chunk_id))

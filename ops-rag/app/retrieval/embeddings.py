from __future__ import annotations

import hashlib
import math
import re
from pathlib import Path
from typing import Protocol, Sequence


class EmbeddingProvider(Protocol):
    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        """Return dense embeddings for document chunks."""

    def embed_query(self, text: str) -> list[float]:
        """Return a dense embedding for one query."""

    def get_dimension(self) -> int:
        """Return embedding dimensionality."""


class DevelopmentEmbeddingProvider:
    """
    Deterministic hash-based embedding used only for local skeleton development.

    This is not a semantic embedding model. It exists so the ingestion and search
    pipeline can run before a real embedding backend is connected.
    """

    _token_pattern = re.compile(r"[A-Za-z0-9_./:-]+|[\u4e00-\u9fff]")

    def __init__(self, dim: int = 64) -> None:
        self.dim = dim

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        return [self._embed_single(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed_single(text)

    def get_dimension(self) -> int:
        return self.dim

    def _embed_single(self, text: str) -> list[float]:
        vector = [0.0] * self.dim
        for token in self._token_pattern.findall(text.lower()):
            digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
            bucket = int.from_bytes(digest, "big") % self.dim
            vector[bucket] += 1.0

        norm = math.sqrt(sum(value * value for value in vector))
        if norm == 0:
            return vector
        return [value / norm for value in vector]


class FastEmbedEmbeddingProvider:
    """Real multilingual embedding provider backed by FastEmbed."""

    def __init__(
        self,
        model_name: str,
        cache_dir: Path | None = None,
        batch_size: int = 32,
        threads: int | None = None,
    ) -> None:
        try:
            from fastembed import TextEmbedding
        except ImportError as exc:  # pragma: no cover - guarded by installation step
            raise RuntimeError(
                "FastEmbed is not installed. Install qdrant-client[fastembed] first."
            ) from exc

        self.model_name = model_name
        self.batch_size = batch_size
        self._dimension = self._resolve_dimension(TextEmbedding, model_name)
        self._encoder = TextEmbedding(
            model_name=model_name,
            cache_dir=str(cache_dir) if cache_dir else None,
            threads=threads,
            lazy_load=True,
        )

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        if not texts:
            return []
        return [
            embedding.tolist()
            for embedding in self._encoder.passage_embed(texts, batch_size=self.batch_size)
        ]

    def embed_query(self, text: str) -> list[float]:
        embeddings = list(self._encoder.query_embed([text]))
        if not embeddings:
            return [0.0] * self._dimension
        return embeddings[0].tolist()

    def get_dimension(self) -> int:
        return self._dimension

    def _resolve_dimension(self, encoder_cls: type, model_name: str) -> int:
        for metadata in encoder_cls.list_supported_models():
            if metadata.get("model") == model_name:
                dimension = metadata.get("dim")
                if isinstance(dimension, int):
                    return dimension
        return int(encoder_cls(model_name=model_name, lazy_load=True).get_embedding_size())

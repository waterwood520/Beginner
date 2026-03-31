from __future__ import annotations

from dataclasses import dataclass, field
import os
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover - optional during early bootstrap
    load_dotenv = None

if load_dotenv is not None:
    load_dotenv(PROJECT_ROOT / ".env", override=False)


@dataclass(frozen=True)
class ChunkingConfig:
    min_chars: int = 180
    target_chars: int = 650
    max_chars: int = 900
    overlap_chars: int = 100


@dataclass(frozen=True)
class IngestConfig:
    sanitized_root: Path = field(
        default_factory=lambda: PROJECT_ROOT / "data" / "sanitized"
    )
    vector_store_root: Path = field(
        default_factory=lambda: PROJECT_ROOT / "vector_store"
    )
    include_suffixes: tuple[str, ...] = (".md", ".txt")
    skip_names: tuple[str, ...] = (
        "README.md",
        "inventory_template.csv",
        "inventory_current.csv",
    )
    ingest_version: str = "v1"


@dataclass(frozen=True)
class EmbeddingConfig:
    provider: str = field(
        default_factory=lambda: os.getenv("RAG_EMBEDDING_PROVIDER", "fastembed")
    )
    model_name: str = field(
        default_factory=lambda: os.getenv(
            "RAG_EMBEDDING_MODEL",
            "BAAI/bge-small-zh-v1.5",
        )
    )
    cache_dir: Path = field(
        default_factory=lambda: Path(
            os.getenv(
                "RAG_EMBEDDING_CACHE_DIR",
                str(PROJECT_ROOT / ".cache" / "fastembed"),
            )
        )
    )
    batch_size: int = field(
        default_factory=lambda: int(os.getenv("RAG_EMBEDDING_BATCH_SIZE", "32"))
    )
    threads: int | None = field(
        default_factory=lambda: _read_optional_int("RAG_EMBEDDING_THREADS")
    )


@dataclass(frozen=True)
class VectorStoreConfig:
    collection_name: str = field(
        default_factory=lambda: os.getenv(
            "RAG_VECTOR_COLLECTION", "ops_knowledge_chunks"
        )
    )
    local_path: Path = field(
        default_factory=lambda: PROJECT_ROOT / "vector_store" / "qdrant"
    )


@dataclass(frozen=True)
class RetrievalConfig:
    retrieval_mode: str = field(
        default_factory=lambda: os.getenv("RAG_RETRIEVAL_MODE", "hybrid").strip()
        or "hybrid"
    )
    top_k: int = field(default_factory=lambda: int(os.getenv("RAG_TOP_K", "5")))
    score_threshold: float | None = field(
        default_factory=lambda: _read_optional_float("RAG_MIN_SCORE", default="0.35")
    )
    candidate_pool_size: int = field(
        default_factory=lambda: int(os.getenv("RAG_CANDIDATE_POOL_SIZE", "60"))
    )
    candidate_pool_multiplier: int = field(
        default_factory=lambda: int(os.getenv("RAG_CANDIDATE_POOL_MULTIPLIER", "10"))
    )
    lexical_candidate_limit: int = field(
        default_factory=lambda: int(os.getenv("RAG_LEXICAL_CANDIDATE_LIMIT", "12"))
    )
    lexical_candidate_min_score: float = field(
        default_factory=lambda: float(
            os.getenv("RAG_LEXICAL_CANDIDATE_MIN_SCORE", "0.22")
        )
    )


@dataclass(frozen=True)
class GenerationConfig:
    provider: str = field(
        default_factory=lambda: os.getenv("RAG_GENERATION_PROVIDER", "extractive")
    )
    model_name: str | None = field(
        default_factory=lambda: _read_optional_str("RAG_GENERATION_MODEL")
    )
    api_base_url: str | None = field(
        default_factory=lambda: _read_optional_str("RAG_GENERATION_API_BASE")
    )
    api_key: str | None = field(
        default_factory=lambda: _read_first_nonempty_env(
            ("RAG_GENERATION_API_KEY", "DASHSCOPE_API_KEY", "OPENAI_API_KEY")
        )
    )
    enable_thinking: bool = field(
        default_factory=lambda: _read_bool("RAG_GENERATION_ENABLE_THINKING", default="false")
    )
    extra_body_json: str | None = field(
        default_factory=lambda: _read_optional_str("RAG_GENERATION_EXTRA_BODY_JSON")
    )
    temperature: float = field(
        default_factory=lambda: float(os.getenv("RAG_GENERATION_TEMPERATURE", "0.2"))
    )
    max_tokens: int = field(
        default_factory=lambda: int(os.getenv("RAG_GENERATION_MAX_TOKENS", "700"))
    )
    timeout_seconds: int = field(
        default_factory=lambda: int(os.getenv("RAG_GENERATION_TIMEOUT_SECONDS", "60"))
    )
    strict: bool = field(
        default_factory=lambda: _read_bool("RAG_GENERATION_STRICT", default="false")
    )


def _read_optional_int(env_name: str) -> int | None:
    raw_value = os.getenv(env_name)
    if raw_value is None or raw_value.strip() == "":
        return None
    return int(raw_value)


def _read_optional_float(env_name: str, default: str | None = None) -> float | None:
    raw_value = os.getenv(env_name, default)
    if raw_value is None or raw_value.strip() == "":
        return None
    return float(raw_value)


def _read_optional_str(env_name: str) -> str | None:
    raw_value = os.getenv(env_name)
    if raw_value is None:
        return None
    value = raw_value.strip()
    return value or None


def _read_first_nonempty_env(env_names: tuple[str, ...]) -> str | None:
    for env_name in env_names:
        value = _read_optional_str(env_name)
        if value:
            return value
    return None


def _read_bool(env_name: str, default: str = "false") -> bool:
    raw_value = os.getenv(env_name, default)
    return raw_value.strip().lower() in {"1", "true", "yes", "on"}

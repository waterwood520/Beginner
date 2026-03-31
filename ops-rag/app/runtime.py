from __future__ import annotations

from .api.service import KnowledgeBaseService
from .config import (
    ChunkingConfig,
    EmbeddingConfig,
    GenerationConfig,
    IngestConfig,
    RetrievalConfig,
    VectorStoreConfig,
)
from .generation.providers import (
    ExtractiveAnswerGenerator,
    OpenAICompatibleAnswerGenerator,
)
from .ingest.chunker import HeadingAwareChunker
from .ingest.cleaner import MarkdownCleaner
from .ingest.pipeline import IngestPipeline
from .ingest.scanner import SanitizedFileScanner
from .ingest.security import SensitiveContentScanner
from .retrieval.embeddings import DevelopmentEmbeddingProvider, FastEmbedEmbeddingProvider
from .retrieval.service import RetrievalService
from .retrieval.vector_store import QdrantVectorStore


def build_ingest_pipeline() -> IngestPipeline:
    ingest_config = IngestConfig()
    chunking_config = ChunkingConfig()
    return IngestPipeline(
        scanner=SanitizedFileScanner(ingest_config),
        sensitive_scanner=SensitiveContentScanner(),
        cleaner=MarkdownCleaner(),
        chunker=HeadingAwareChunker(chunking_config, ingest_config.ingest_version),
    )


def build_retrieval_service(
    retrieval_config: RetrievalConfig | None = None,
) -> RetrievalService:
    embedding_config = EmbeddingConfig()
    effective_retrieval_config = retrieval_config or RetrievalConfig()
    vector_store_config = VectorStoreConfig()

    store = QdrantVectorStore(
        local_path=vector_store_config.local_path,
        collection_name=vector_store_config.collection_name,
    )
    provider = build_embedding_provider(embedding_config)
    return RetrievalService(
        store=store,
        embedding_provider=provider,
        retrieval_mode=effective_retrieval_config.retrieval_mode,
        score_threshold=effective_retrieval_config.score_threshold,
        candidate_pool_size=effective_retrieval_config.candidate_pool_size,
        candidate_pool_multiplier=effective_retrieval_config.candidate_pool_multiplier,
        lexical_candidate_limit=effective_retrieval_config.lexical_candidate_limit,
        lexical_candidate_min_score=effective_retrieval_config.lexical_candidate_min_score,
    )


def build_knowledge_base_service(
    retrieval_config: RetrievalConfig | None = None,
) -> KnowledgeBaseService:
    return KnowledgeBaseService(
        ingest_pipeline=build_ingest_pipeline(),
        retrieval_service=build_retrieval_service(retrieval_config=retrieval_config),
        answer_generator=build_answer_generator(GenerationConfig()),
    )


def build_embedding_provider(config: EmbeddingConfig):
    if config.provider == "development":
        return DevelopmentEmbeddingProvider()
    if config.provider != "fastembed":
        raise ValueError(f"Unsupported embedding provider: {config.provider}")
    return FastEmbedEmbeddingProvider(
        model_name=config.model_name,
        cache_dir=config.cache_dir,
        batch_size=config.batch_size,
        threads=config.threads,
    )


def build_answer_generator(config: GenerationConfig):
    fallback = ExtractiveAnswerGenerator()
    if config.provider == "extractive":
        return fallback

    if config.provider != "openai_compatible":
        raise ValueError(f"Unsupported generation provider: {config.provider}")

    missing_fields = [
        field_name
        for field_name, value in (
            ("RAG_GENERATION_MODEL", config.model_name),
            ("RAG_GENERATION_API_BASE", config.api_base_url),
            ("RAG_GENERATION_API_KEY", config.api_key),
        )
        if not value
    ]
    if missing_fields:
        if config.strict:
            joined = ", ".join(missing_fields)
            raise ValueError(f"Missing generation config: {joined}")
        return fallback

    return OpenAICompatibleAnswerGenerator(
        model_name=config.model_name,
        api_base_url=config.api_base_url,
        api_key=config.api_key,
        temperature=config.temperature,
        max_tokens=config.max_tokens,
        timeout_seconds=config.timeout_seconds,
        fallback_generator=fallback,
        enable_thinking=config.enable_thinking,
        extra_body_json=config.extra_body_json,
        strict=config.strict,
    )

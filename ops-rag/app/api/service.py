from __future__ import annotations

import re

from app.api.schemas import AnswerReference, AskResponse
from app.generation.providers import AnswerGenerator
from app.ingest.pipeline import IngestPipeline
from app.models import IngestionReport
from app.prompts.qa_prompt import build_qa_prompt
from app.retrieval.service import RetrievalService


class KnowledgeBaseService:
    """
    High-level service that rebuilds the knowledge base and prepares answers.

    This service uses a real embedding backend, a persistent vector store, and
    a pluggable answer generator. By default it runs in a fully local,
    extractive mode; if an OpenAI-compatible endpoint is configured, the same
    retrieval boundary can be reused for real answer generation.
    """

    def __init__(
        self,
        ingest_pipeline: IngestPipeline,
        retrieval_service: RetrievalService,
        answer_generator: AnswerGenerator,
    ) -> None:
        self.ingest_pipeline = ingest_pipeline
        self.retrieval_service = retrieval_service
        self.answer_generator = answer_generator

    def close(self) -> None:
        store = getattr(self.retrieval_service, "store", None)
        if store is not None and hasattr(store, "close"):
            store.close()

    def rebuild_index(self) -> IngestionReport:
        chunks, report = self.ingest_pipeline.run()
        self.retrieval_service.rebuild_index(chunks)
        return report

    def answer(self, question: str, limit: int = 5) -> AskResponse:
        matches = self.retrieval_service.search(question=question, limit=limit)
        references = [
            AnswerReference(
                source=match.chunk.source,
                title_path=match.chunk.title_path,
                score=match.score,
                chunk_id=match.chunk.chunk_id,
                preview=self._build_reference_preview(match.chunk.content),
            )
            for match in matches
        ]
        prompt_preview = build_qa_prompt(question=question, references=matches)
        generation_result = self.answer_generator.generate(
            question=question,
            references=matches,
            prompt=prompt_preview,
        )

        return AskResponse(
            question=question,
            answer=generation_result.answer,
            answer_mode=generation_result.mode,
            answer_warning=generation_result.warning,
            references=references,
            prompt_preview=prompt_preview,
        )

    def _build_reference_preview(self, content: str, limit: int = 220) -> str:
        lines = content.splitlines()
        if lines and lines[0].startswith("标题路径："):
            content = "\n".join(lines[1:])
        compact = re.sub(r"\s+", " ", content).strip()
        if len(compact) <= limit:
            return compact
        return compact[: limit - 1].rstrip() + "…"

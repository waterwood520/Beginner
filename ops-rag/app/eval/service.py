from __future__ import annotations

from app.eval.schemas import (
    EvalReferenceSummary,
    RetrievalEvalCase,
    RetrievalEvalCaseResult,
    RetrievalEvalReport,
)
from app.models import SearchMatch
from app.retrieval.service import RetrievalService


class RetrievalEvalService:
    """Evaluates retrieval behavior against a small labeled question set."""

    def __init__(self, retrieval_service: RetrievalService) -> None:
        self.retrieval_service = retrieval_service

    def run(
        self,
        cases: list[RetrievalEvalCase],
        dataset_path: str,
        limit: int = 5,
    ) -> RetrievalEvalReport:
        results = [self.evaluate_case(case, limit=limit) for case in cases]

        retrieve_cases = [case for case in cases if case.expected_behavior == "retrieve"]
        reject_cases = [case for case in cases if case.expected_behavior == "reject"]
        retrieve_results = [
            result
            for result, case in zip(results, cases)
            if case.expected_behavior == "retrieve"
        ]
        reject_results = [
            result
            for result, case in zip(results, cases)
            if case.expected_behavior == "reject"
        ]

        passed_cases = sum(1 for result in results if result.passed)
        answered_retrieve_cases = sum(
            1 for result in retrieve_results if result.retrieved
        )
        top1_topic_hits = [
            result.top1_topic_hit
            for result in retrieve_results
            if result.top1_topic_hit is not None
        ]
        source_hits = [
            result.topk_source_hit
            for result in retrieve_results
            if result.topk_source_hit is not None
        ]
        title_hits = [
            result.title_keyword_hit
            for result in retrieve_results
            if result.title_keyword_hit is not None
        ]
        content_hits = [
            result.content_keyword_hit
            for result in retrieve_results
            if result.content_keyword_hit is not None
        ]
        reject_hits = [not result.retrieved for result in reject_results]

        return RetrievalEvalReport(
            dataset_path=dataset_path,
            total_cases=len(cases),
            retrieve_cases=len(retrieve_cases),
            reject_cases=len(reject_cases),
            passed_cases=passed_cases,
            overall_pass_rate=_safe_rate(passed_cases, len(cases)),
            answered_retrieve_cases=answered_retrieve_cases,
            answered_retrieve_rate=_optional_rate(
                answered_retrieve_cases, len(retrieve_results)
            ),
            top1_topic_accuracy=_optional_bool_rate(top1_topic_hits),
            source_hit_rate=_optional_bool_rate(source_hits),
            title_keyword_hit_rate=_optional_bool_rate(title_hits),
            content_keyword_hit_rate=_optional_bool_rate(content_hits),
            reject_accuracy=_optional_bool_rate(reject_hits),
            results=results,
        )

    def evaluate_case(
        self,
        case: RetrievalEvalCase,
        limit: int = 5,
    ) -> RetrievalEvalCaseResult:
        matches = self.retrieval_service.search(question=case.question, limit=limit)
        retrieved = bool(matches)
        references = [
            EvalReferenceSummary(
                source=match.chunk.source,
                title_path=match.chunk.title_path,
                score=match.score,
                chunk_id=match.chunk.chunk_id,
            )
            for match in matches
        ]
        top1_topic = self._infer_topic(matches[0]) if matches else None

        if case.expected_behavior == "reject":
            failure_reasons: list[str] = []
            if retrieved:
                failure_reasons.append("expected rejection but retrieved references")
            return RetrievalEvalCaseResult(
                case_id=case.case_id,
                question=case.question,
                expected_behavior=case.expected_behavior,
                retrieved=retrieved,
                reference_count=len(matches),
                passed=not retrieved,
                failure_reasons=failure_reasons,
                references=references,
            )

        top1_topic_hit = (
            top1_topic in case.expected_topics if case.expected_topics else retrieved
        )
        topk_source_hit = (
            any(match.chunk.source in case.expected_sources for match in matches)
            if case.expected_sources
            else retrieved
        )
        title_keyword_hit = (
            self._keywords_hit(case.expected_title_keywords, [match.chunk.title_path for match in matches])
            if case.expected_title_keywords
            else retrieved
        )
        content_keyword_hit = (
            self._keywords_hit(
                case.expected_content_keywords,
                [match.chunk.content for match in matches],
            )
            if case.expected_content_keywords
            else retrieved
        )

        passed = (
            retrieved
            and top1_topic_hit
            and topk_source_hit
            and (title_keyword_hit or content_keyword_hit)
        )

        failure_reasons = self._build_failure_reasons(
            retrieved=retrieved,
            top1_topic_hit=top1_topic_hit,
            topk_source_hit=topk_source_hit,
            title_keyword_hit=title_keyword_hit,
            content_keyword_hit=content_keyword_hit,
        )

        return RetrievalEvalCaseResult(
            case_id=case.case_id,
            question=case.question,
            expected_behavior=case.expected_behavior,
            retrieved=retrieved,
            reference_count=len(matches),
            top1_topic=top1_topic,
            top1_topic_hit=top1_topic_hit,
            topk_source_hit=topk_source_hit,
            title_keyword_hit=title_keyword_hit,
            content_keyword_hit=content_keyword_hit,
            passed=passed,
            failure_reasons=failure_reasons,
            references=references,
        )

    def _infer_topic(self, match: SearchMatch) -> str:
        return match.chunk.source.split("/", maxsplit=1)[0]

    def _keywords_hit(self, keywords: list[str], texts: list[str]) -> bool:
        combined_text = "\n".join(texts).lower()
        return all(keyword.lower() in combined_text for keyword in keywords)

    def _build_failure_reasons(
        self,
        *,
        retrieved: bool,
        top1_topic_hit: bool,
        topk_source_hit: bool,
        title_keyword_hit: bool,
        content_keyword_hit: bool,
    ) -> list[str]:
        reasons: list[str] = []
        if not retrieved:
            reasons.append("no references returned")
            return reasons
        if not top1_topic_hit:
            reasons.append("top1 topic mismatch")
        if not topk_source_hit:
            reasons.append("expected source not found in top results")
        if not (title_keyword_hit or content_keyword_hit):
            reasons.append("expected semantic anchors not found in top results")
        return reasons


def _safe_rate(numerator: int, denominator: int) -> float:
    if denominator == 0:
        return 0.0
    return round(numerator / denominator, 4)


def _optional_rate(numerator: int, denominator: int) -> float | None:
    if denominator == 0:
        return None
    return round(numerator / denominator, 4)


def _optional_bool_rate(values: list[bool]) -> float | None:
    if not values:
        return None
    return round(sum(1 for value in values if value) / len(values), 4)

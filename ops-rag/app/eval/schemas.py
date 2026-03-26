from __future__ import annotations

from dataclasses import asdict, dataclass, field


@dataclass(frozen=True)
class RetrievalEvalCase:
    case_id: str
    question: str
    expected_behavior: str = "retrieve"
    expected_topics: list[str] = field(default_factory=list)
    expected_sources: list[str] = field(default_factory=list)
    expected_title_keywords: list[str] = field(default_factory=list)
    expected_content_keywords: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    notes: str = ""

    @classmethod
    def from_dict(cls, payload: dict) -> "RetrievalEvalCase":
        expected_behavior = payload.get("expected_behavior", "retrieve")
        if expected_behavior not in {"retrieve", "reject"}:
            raise ValueError(
                f"Unsupported expected_behavior for {payload.get('case_id')}: "
                f"{expected_behavior}"
            )
        return cls(
            case_id=payload["case_id"],
            question=payload["question"],
            expected_behavior=expected_behavior,
            expected_topics=list(payload.get("expected_topics", [])),
            expected_sources=list(payload.get("expected_sources", [])),
            expected_title_keywords=list(payload.get("expected_title_keywords", [])),
            expected_content_keywords=list(
                payload.get("expected_content_keywords", [])
            ),
            tags=list(payload.get("tags", [])),
            notes=payload.get("notes", ""),
        )


@dataclass(frozen=True)
class EvalReferenceSummary:
    source: str
    title_path: str
    score: float
    chunk_id: str


@dataclass
class RetrievalEvalCaseResult:
    case_id: str
    question: str
    expected_behavior: str
    retrieved: bool
    reference_count: int
    top1_topic: str | None = None
    top1_topic_hit: bool | None = None
    topk_source_hit: bool | None = None
    title_keyword_hit: bool | None = None
    content_keyword_hit: bool | None = None
    passed: bool = False
    failure_reasons: list[str] = field(default_factory=list)
    references: list[EvalReferenceSummary] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "case_id": self.case_id,
            "question": self.question,
            "expected_behavior": self.expected_behavior,
            "retrieved": self.retrieved,
            "reference_count": self.reference_count,
            "top1_topic": self.top1_topic,
            "top1_topic_hit": self.top1_topic_hit,
            "topk_source_hit": self.topk_source_hit,
            "title_keyword_hit": self.title_keyword_hit,
            "content_keyword_hit": self.content_keyword_hit,
            "passed": self.passed,
            "failure_reasons": list(self.failure_reasons),
            "references": [asdict(reference) for reference in self.references],
        }


@dataclass
class RetrievalEvalReport:
    dataset_path: str
    total_cases: int
    retrieve_cases: int
    reject_cases: int
    passed_cases: int
    overall_pass_rate: float
    answered_retrieve_cases: int
    answered_retrieve_rate: float | None
    top1_topic_accuracy: float | None
    source_hit_rate: float | None
    title_keyword_hit_rate: float | None
    content_keyword_hit_rate: float | None
    reject_accuracy: float | None
    results: list[RetrievalEvalCaseResult] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "dataset_path": self.dataset_path,
            "total_cases": self.total_cases,
            "retrieve_cases": self.retrieve_cases,
            "reject_cases": self.reject_cases,
            "passed_cases": self.passed_cases,
            "overall_pass_rate": self.overall_pass_rate,
            "answered_retrieve_cases": self.answered_retrieve_cases,
            "answered_retrieve_rate": self.answered_retrieve_rate,
            "top1_topic_accuracy": self.top1_topic_accuracy,
            "source_hit_rate": self.source_hit_rate,
            "title_keyword_hit_rate": self.title_keyword_hit_rate,
            "content_keyword_hit_rate": self.content_keyword_hit_rate,
            "reject_accuracy": self.reject_accuracy,
            "results": [result.to_dict() for result in self.results],
        }

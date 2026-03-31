from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class AnswerReference:
    source: str
    title_path: str
    score: float
    chunk_id: str
    preview: str = ""


@dataclass
class AskResponse:
    question: str
    answer: str
    answer_mode: str = "extractive"
    answer_warning: str | None = None
    references: list[AnswerReference] = field(default_factory=list)
    prompt_preview: str = ""

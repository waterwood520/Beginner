from __future__ import annotations

import json
from pathlib import Path

from app.eval.schemas import RetrievalEvalCase


def load_retrieval_eval_cases(dataset_path: Path) -> list[RetrievalEvalCase]:
    if not dataset_path.exists():
        raise FileNotFoundError(f"Dataset not found: {dataset_path}")

    cases: list[RetrievalEvalCase] = []
    for line_number, raw_line in enumerate(
        dataset_path.read_text(encoding="utf-8").splitlines(),
        start=1,
    ):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        try:
            payload = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(
                f"Invalid JSON on line {line_number} of {dataset_path}"
            ) from exc
        cases.append(RetrievalEvalCase.from_dict(payload))
    return cases

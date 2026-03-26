from __future__ import annotations

from pathlib import Path

from app.config import IngestConfig
from app.models import IngestCandidate


class SanitizedFileScanner:
    """Scans sanitized data files that are eligible for indexing."""

    def __init__(self, config: IngestConfig) -> None:
        self.config = config

    def scan(self) -> list[IngestCandidate]:
        candidates: list[IngestCandidate] = []
        root = self.config.sanitized_root
        if not root.exists():
            return candidates

        for path in sorted(root.rglob("*")):
            if not path.is_file():
                continue
            if path.name.startswith("."):
                continue
            if path.name in self.config.skip_names:
                continue
            if path.suffix.lower() not in self.config.include_suffixes:
                continue
            topic = self._infer_topic(path)
            doc_type = "markdown" if path.suffix.lower() == ".md" else "text"
            candidates.append(
                IngestCandidate(
                    source_path=path.relative_to(root).as_posix(),
                    topic=topic,
                    doc_type=doc_type,
                )
            )
        return candidates

    def absolute_path(self, candidate: IngestCandidate) -> Path:
        return self.config.sanitized_root / candidate.source_path

    def _infer_topic(self, path: Path) -> str:
        relative = path.relative_to(self.config.sanitized_root)
        if len(relative.parts) > 1:
            return relative.parts[0]
        return "misc"

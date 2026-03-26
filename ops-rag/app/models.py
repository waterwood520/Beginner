from __future__ import annotations

from dataclasses import asdict, dataclass, field


@dataclass(frozen=True)
class IngestCandidate:
    source_path: str
    topic: str
    doc_type: str


@dataclass(frozen=True)
class SensitiveHit:
    pattern_name: str
    line_number: int
    excerpt: str
    severity: str = "warning"


@dataclass(frozen=True)
class DocumentChunk:
    source: str
    topic: str
    title_path: str
    chunk_id: str
    content: str
    contains_code: bool
    char_count: int
    doc_type: str
    sensitivity_level: str = "sanitized"
    ingest_version: str = "v1"


@dataclass(frozen=True)
class SearchMatch:
    chunk: DocumentChunk
    score: float


@dataclass
class FileIngestResult:
    source: str
    topic: str
    status: str
    chunk_count: int
    sensitive_hits: list[SensitiveHit] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "source": self.source,
            "topic": self.topic,
            "status": self.status,
            "chunk_count": self.chunk_count,
            "sensitive_hits": [asdict(hit) for hit in self.sensitive_hits],
            "notes": list(self.notes),
        }


@dataclass
class IngestionReport:
    scanned_files: int = 0
    processed_files: int = 0
    blocked_files: int = 0
    flagged_files: int = 0
    indexed_chunks: int = 0
    results: list[FileIngestResult] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "scanned_files": self.scanned_files,
            "processed_files": self.processed_files,
            "blocked_files": self.blocked_files,
            "flagged_files": self.flagged_files,
            "indexed_chunks": self.indexed_chunks,
            "results": [result.to_dict() for result in self.results],
        }

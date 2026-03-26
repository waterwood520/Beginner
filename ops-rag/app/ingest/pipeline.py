from __future__ import annotations

from app.ingest.chunker import HeadingAwareChunker
from app.ingest.cleaner import MarkdownCleaner
from app.ingest.scanner import SanitizedFileScanner
from app.ingest.security import SensitiveContentScanner
from app.models import DocumentChunk, FileIngestResult, IngestionReport


class IngestPipeline:
    """Orchestrates scanning, cleaning, sensitivity checks, and chunking."""

    def __init__(
        self,
        scanner: SanitizedFileScanner,
        sensitive_scanner: SensitiveContentScanner,
        cleaner: MarkdownCleaner,
        chunker: HeadingAwareChunker,
    ) -> None:
        self.scanner = scanner
        self.sensitive_scanner = sensitive_scanner
        self.cleaner = cleaner
        self.chunker = chunker

    def run(self) -> tuple[list[DocumentChunk], IngestionReport]:
        candidates = self.scanner.scan()
        report = IngestionReport(scanned_files=len(candidates))
        indexed_chunks: list[DocumentChunk] = []

        for candidate in candidates:
            absolute_path = self.scanner.absolute_path(candidate)
            try:
                raw_text = absolute_path.read_text(encoding="utf-8")
            except OSError as exc:
                report.blocked_files += 1
                report.results.append(
                    FileIngestResult(
                        source=candidate.source_path,
                        topic=candidate.topic,
                        status="error",
                        chunk_count=0,
                        notes=[f"文件读取失败: {exc}"],
                    )
                )
                continue

            sensitive_hits = self.sensitive_scanner.scan(raw_text)
            cleaned_text = self.cleaner.clean(raw_text)
            chunks = self.chunker.chunk(candidate, cleaned_text)

            status = "ready"
            notes: list[str] = []
            if sensitive_hits:
                status = "needs_review"
                notes.append("命中二次敏感信息扫描，已跳过索引。")
                report.flagged_files += 1
                report.blocked_files += 1
            elif not chunks:
                status = "empty"
                notes.append("清洗后没有可用内容，已跳过索引。")
                report.blocked_files += 1

            if status == "ready":
                indexed_chunks.extend(chunks)
                report.processed_files += 1
                report.indexed_chunks += len(chunks)

            report.results.append(
                FileIngestResult(
                    source=candidate.source_path,
                    topic=candidate.topic,
                    status=status,
                    chunk_count=len(chunks),
                    sensitive_hits=sensitive_hits,
                    notes=notes,
                )
            )

        return indexed_chunks, report

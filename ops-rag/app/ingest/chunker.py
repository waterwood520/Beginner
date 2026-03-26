from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from app.config import ChunkingConfig
from app.models import DocumentChunk, IngestCandidate


@dataclass(frozen=True)
class _Section:
    title_path: tuple[str, ...]
    body: str


class HeadingAwareChunker:
    """Chunks markdown/text files using title-aware and block-aware rules."""

    _heading_pattern = re.compile(r"^(#{1,6})\s+(.*)$")

    def __init__(self, config: ChunkingConfig, ingest_version: str) -> None:
        self.config = config
        self.ingest_version = ingest_version

    def chunk(self, candidate: IngestCandidate, text: str) -> list[DocumentChunk]:
        sections = self._split_sections(candidate, text)
        chunks: list[DocumentChunk] = []
        chunk_index = 1

        for section in sections:
            for body in self._chunk_section_body(section.body):
                if not body.strip():
                    continue
                title_path = " > ".join(section.title_path)
                content = f"标题路径：{title_path}\n\n{body.strip()}"
                chunks.append(
                    DocumentChunk(
                        source=candidate.source_path,
                        topic=candidate.topic,
                        title_path=title_path,
                        chunk_id=self._make_chunk_id(candidate.source_path, chunk_index),
                        content=content,
                        contains_code="```" in body,
                        char_count=len(content),
                        doc_type=candidate.doc_type,
                        ingest_version=self.ingest_version,
                    )
                )
                chunk_index += 1
        return chunks

    def _split_sections(self, candidate: IngestCandidate, text: str) -> list[_Section]:
        if candidate.doc_type != "markdown":
            title = Path(candidate.source_path).stem
            return [_Section(title_path=(title,), body=text.strip())]

        sections: list[_Section] = []
        stack: list[str] = []
        current_path = (Path(candidate.source_path).stem,)
        current_lines: list[str] = []
        in_code_block = False

        for line in text.splitlines():
            stripped = line.strip()
            if stripped.startswith("```"):
                in_code_block = not in_code_block
                current_lines.append(line)
                continue

            heading_match = self._heading_pattern.match(line)
            if heading_match and not in_code_block:
                if any(item.strip() for item in current_lines):
                    sections.append(
                        _Section(title_path=current_path, body="\n".join(current_lines).strip())
                    )
                level = len(heading_match.group(1))
                heading_text = heading_match.group(2).strip()
                stack = stack[: level - 1] + [heading_text]
                current_path = tuple(stack)
                current_lines = []
                continue

            current_lines.append(line)

        if any(item.strip() for item in current_lines):
            sections.append(_Section(title_path=current_path, body="\n".join(current_lines).strip()))

        return sections or [_Section(title_path=current_path, body=text.strip())]

    def _chunk_section_body(self, body: str) -> list[str]:
        blocks = self._split_blocks(body)
        if not blocks:
            return []

        outputs: list[str] = []
        current_blocks: list[str] = []

        for block in blocks:
            for normalized_block in self._split_large_block(block):
                candidate_blocks = current_blocks + [normalized_block]
                if current_blocks and self._join_length(candidate_blocks) > self.config.max_chars:
                    outputs.append("\n\n".join(current_blocks).strip())
                    current_blocks = self._select_overlap_blocks(current_blocks)
                current_blocks.append(normalized_block)

        if current_blocks:
            if (
                outputs
                and self._join_length(current_blocks) < self.config.min_chars
                and self._join_length([outputs[-1], "\n\n".join(current_blocks)]) <= 1200
            ):
                outputs[-1] = outputs[-1].rstrip() + "\n\n" + "\n\n".join(current_blocks).strip()
            else:
                outputs.append("\n\n".join(current_blocks).strip())
        return outputs

    def _split_blocks(self, body: str) -> list[str]:
        blocks: list[str] = []
        current: list[str] = []
        in_code_block = False

        for line in body.splitlines():
            stripped = line.strip()
            if stripped.startswith("```"):
                if not in_code_block and any(item.strip() for item in current):
                    blocks.append("\n".join(current).strip())
                    current = []
                current.append(line)
                in_code_block = not in_code_block
                if not in_code_block:
                    blocks.append("\n".join(current).strip())
                    current = []
                continue

            if in_code_block:
                current.append(line)
                continue

            if not stripped:
                if any(item.strip() for item in current):
                    blocks.append("\n".join(current).strip())
                    current = []
                continue

            current.append(line)

        if any(item.strip() for item in current):
            blocks.append("\n".join(current).strip())

        return blocks

    def _split_large_block(self, block: str) -> list[str]:
        if len(block) <= self.config.max_chars:
            return [block]

        parts: list[str] = []
        remaining = block
        step = max(self.config.max_chars - self.config.overlap_chars, 1)

        while len(remaining) > self.config.max_chars:
            parts.append(remaining[: self.config.max_chars].strip())
            remaining = remaining[step:].lstrip()
        if remaining:
            parts.append(remaining.strip())
        return parts

    def _select_overlap_blocks(self, blocks: list[str]) -> list[str]:
        overlap: list[str] = []
        total = 0
        for block in reversed(blocks):
            candidate_total = total + len(block)
            if overlap and candidate_total > self.config.overlap_chars:
                break
            overlap.insert(0, block)
            total = candidate_total
            if total >= self.config.overlap_chars:
                break
        return overlap

    def _join_length(self, blocks: list[str]) -> int:
        if not blocks:
            return 0
        return len("\n\n".join(blocks))

    def _make_chunk_id(self, source_path: str, chunk_index: int) -> str:
        source_key = re.sub(r"[^a-zA-Z0-9]+", "_", source_path).strip("_").lower()
        return f"{source_key}_{chunk_index:03d}"

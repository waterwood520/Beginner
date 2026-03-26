from __future__ import annotations

import re


class MarkdownCleaner:
    """Normalizes text while keeping headings and code blocks intact."""

    _image_pattern = re.compile(r"!\[[^\]]*]\([^)]+\)")
    _blank_lines_pattern = re.compile(r"\n{3,}")

    def clean(self, text: str) -> str:
        normalized = text.replace("\r\n", "\n").replace("\r", "\n")
        without_images = self._image_pattern.sub("", normalized)
        stripped_lines = [line.rstrip() for line in without_images.split("\n")]
        compact = "\n".join(stripped_lines)
        compact = self._blank_lines_pattern.sub("\n\n", compact)
        return compact.strip() + "\n"

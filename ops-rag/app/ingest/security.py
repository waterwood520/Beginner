from __future__ import annotations

import re
from dataclasses import dataclass

from app.models import SensitiveHit


@dataclass(frozen=True)
class _PatternRule:
    name: str
    pattern: re.Pattern[str]
    severity: str = "warning"


class SensitiveContentScanner:
    """Lightweight scanner used before indexing sanitized files."""

    def __init__(self) -> None:
        self.rules = (
            _PatternRule(
                name="ipv4_address",
                pattern=re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b"),
            ),
            _PatternRule(
                name="email_address",
                pattern=re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
            ),
            _PatternRule(
                name="feishu_link",
                pattern=re.compile(r"https?://[^\s)]+\.feishu\.cn[^\s)]*"),
                severity="high",
            ),
            _PatternRule(
                name="password_assignment",
                pattern=re.compile(r"(?i)\b(passwd|password)\s*[:=]\s*(?!<)[^\s]+"),
                severity="high",
            ),
            _PatternRule(
                name="host_assignment",
                pattern=re.compile(r"(?i)\bHOST\s*=\s*(?!<)[^\s)]+"),
            ),
            _PatternRule(
                name="service_name_assignment",
                pattern=re.compile(r"(?i)\bSERVICE_NAME\s*=\s*(?!<)[^\s)]+"),
            ),
            _PatternRule(
                name="sid_assignment",
                pattern=re.compile(r"(?i)\bSID\s*=\s*(?!<)[^\s)]+"),
            ),
        )

    def scan(self, text: str) -> list[SensitiveHit]:
        hits: list[SensitiveHit] = []
        for line_number, line in enumerate(text.splitlines(), start=1):
            for rule in self.rules:
                match = rule.pattern.search(line)
                if not match:
                    continue
                hits.append(
                    SensitiveHit(
                        pattern_name=rule.name,
                        line_number=line_number,
                        excerpt=line.strip()[:200],
                        severity=rule.severity,
                    )
                )
        return hits

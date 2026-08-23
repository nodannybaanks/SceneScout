"""Input normalization for pasted screenplay/scene text."""

from __future__ import annotations

import re
from dataclasses import dataclass

_HEADING_RE = re.compile(r"^\s*(INT|EXT|INT\./EXT|I/E)[\.\s]", re.IGNORECASE | re.MULTILINE)


@dataclass(frozen=True)
class IngestResult:
    text: str
    warnings: list[str]
    detected_headings: list[str]


def normalize_screenplay(
    raw: str,
    *,
    max_chars: int = 20000,
) -> IngestResult:
    warnings: list[str] = []
    if raw is None:
        raise ValueError("screenplay text is required")
    text = raw.replace("\r\n", "\n").replace("\r", "\n")
    text = text.strip()
    if not text:
        raise ValueError("screenplay text is empty")
    if len(text) > max_chars:
        warnings.append(f"input truncated to {max_chars} characters")
        text = text[:max_chars]
    headings = [m.group(0).strip() + "..." for m in _HEADING_RE.finditer(text)]
    unique_headings: list[str] = []
    for h in headings:
        if h not in unique_headings:
            unique_headings.append(h)
    if not unique_headings:
        warnings.append("no standard INT/EXT scene heading detected; treating input as one scene")
    return IngestResult(text=text, warnings=warnings, detected_headings=unique_headings[:5])

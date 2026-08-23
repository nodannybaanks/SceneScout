"""Citation utilities: numbered source chips and citation integrity checks."""

from __future__ import annotations

from .evidence import is_valid_url
from .models import EvidenceItem, FactorCard


def build_source_chips(evidence: list[EvidenceItem]) -> list[dict[str, str]]:
    chips: list[dict[str, str]] = []
    for idx, item in enumerate(evidence, start=1):
        chips.append({"n": str(idx), "title": item.title[:80], "url": item.url})
    return chips


def assert_citations_intact(card: FactorCard) -> None:
    for item in card.evidence:
        if not is_valid_url(item.url):
            raise ValueError(f"invalid evidence URL retained: {item.url!r}")
        if not item.title:
            raise ValueError("evidence item missing title")
        if not item.retrieved_at:
            raise ValueError("evidence item missing retrieval timestamp")


def dedupe_evidence(items: list[EvidenceItem]) -> list[EvidenceItem]:
    seen: set[str] = set()
    out: list[EvidenceItem] = []
    for item in items:
        if item.url in seen:
            continue
        seen.add(item.url)
        out.append(item)
    return out

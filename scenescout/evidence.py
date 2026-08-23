"""Evidence normalization: raw Parallel results -> deduplicated EvidenceItems."""

from __future__ import annotations

from urllib.parse import urlparse

from .config import Settings
from .models import EvidenceItem
from .parallel_search import RawSearchResult


def is_valid_url(url: str) -> bool:
    try:
        parsed = urlparse(url)
    except ValueError:
        return False
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def normalize_evidence(
    raw_results: list[RawSearchResult],
    settings: Settings,
) -> list[EvidenceItem]:
    from .models import utc_now

    items: list[EvidenceItem] = []
    seen_urls: set[str] = set()
    for raw in raw_results:
        url = raw.url.strip()
        if not is_valid_url(url):
            continue
        if url in seen_urls:
            continue
        seen_urls.add(url)
        snippet = " ".join(raw.excerpts).strip()
        if len(snippet) > settings.snippet_max_chars:
            snippet = snippet[: settings.snippet_max_chars] + "…"
        items.append(
            EvidenceItem(
                query=raw.query,
                title=raw.title.strip() or url,
                url=url,
                snippet=snippet,
                retrieved_at=utc_now(),
                evidence_id=f"e{len(items) + 1}",
                search_objective=raw.objective,
                search_queries=list(raw.search_queries),
            )
        )
    return items[: max(3, min(10, settings.results_per_query * 2))]

"""Runtime adapter for the Parallel Search API (official parallel-web SDK)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Protocol

from .config import Settings


class SearchFailure(RuntimeError):
    pass


@dataclass(frozen=True)
class RawSearchResult:
    # `query` is retained for compatibility, but a multi-query Parallel request
    # has no reliable per-result query origin. In that case it contains the full
    # query set joined for human-readable provenance.
    query: str
    title: str
    url: str
    excerpts: list[str]
    publish_date: str | None = None
    objective: str = ""
    search_queries: tuple[str, ...] = ()


@dataclass(frozen=True)
class SearchCall:
    objective: str
    queries: list[str]


class SearchProvider(Protocol):
    def search(self, call: SearchCall) -> list[RawSearchResult]: ...


def _get(item: Any, name: str, default: Any = "") -> Any:
    value = getattr(item, name, None)
    if value is None and isinstance(item, dict):
        value = item.get(name)
    return default if value is None else value


def _coerce_result(call: SearchCall, item: Any) -> RawSearchResult:
    title = _get(item, "title") or ""
    url = _get(item, "url") or ""
    excerpts = [e for e in (_get(item, "excerpts", []) or []) if isinstance(e, str)]
    publish_date = _get(item, "publish_date")
    return RawSearchResult(
        query=" | ".join(call.queries),
        title=str(title),
        url=str(url),
        excerpts=excerpts,
        publish_date=publish_date if isinstance(publish_date, str) else None,
        objective=call.objective,
        search_queries=tuple(call.queries),
    )


class ParallelSearchClient:
    """Calls the live Parallel Search API through the official SDK."""

    def __init__(self, settings: Settings):
        self._settings = settings
        self._client: Any = None
        self.last_error: str | None = None

    @property
    def name(self) -> str:
        return "parallel-search-v1"

    def _ensure_client(self) -> Any:
        if self._client is None:
            if not self._settings.parallel_api_key:
                raise SearchFailure("PARALLEL_API_KEY is not configured")
            try:
                from parallel import Parallel
            except ImportError as exc:
                raise SearchFailure("official parallel-web SDK is not installed") from exc
            self._client = Parallel(api_key=self._settings.parallel_api_key)
        return self._client

    def search(self, call: SearchCall) -> list[RawSearchResult]:
        client = self._ensure_client()
        kwargs: dict[str, Any] = {
            "objective": call.objective,
            "search_queries": call.queries,
            "max_results": max(
                3,
                min(10, len(call.queries) * self._settings.results_per_query),
            ),
        }
        if self._settings.parallel_mode:
            kwargs["mode"] = self._settings.parallel_mode
        try:
            response = client.search(**kwargs)
        except TypeError:
            # Compatibility with older SDKs that do not expose optional controls.
            kwargs.pop("max_results", None)
            kwargs.pop("mode", None)
            try:
                response = client.search(**kwargs)
            except Exception as exc:
                self.last_error = f"{type(exc).__name__}: {exc}"
                raise SearchFailure(self.last_error) from exc
        except Exception as exc:
            self.last_error = f"{type(exc).__name__}: {exc}"
            raise SearchFailure(self.last_error) from exc
        raw_results = getattr(response, "results", None)
        if raw_results is None and isinstance(response, dict):
            raw_results = response.get("results")
        return [_coerce_result(call, item) for item in (raw_results or [])]


def retrieval_timestamp() -> datetime:
    return datetime.now(UTC)

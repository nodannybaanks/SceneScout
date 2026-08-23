"""Parallel Search adapter runtime tests (official SDK mocked at module boundary)."""

from __future__ import annotations

from datetime import UTC

import pytest

from scenescout.evidence import is_valid_url, normalize_evidence
from scenescout.parallel_search import ParallelSearchClient, SearchCall, SearchFailure
from tests.conftest import install_fake_parallel_module


def test_runtime_invocation_through_official_sdk(settings, monkeypatch):
    recorder: dict = {}
    install_fake_parallel_module(monkeypatch, recorder)
    client = ParallelSearchClient(settings)
    results = client.search(
        SearchCall(objective="Current rail schedule", queries=["last train union station"])
    )
    assert recorder["api_key"] == "test-parallel-key-456"
    assert len(recorder["search_calls"]) == 1
    call_kwargs = recorder["search_calls"][0]
    assert call_kwargs["objective"] == "Current rail schedule"
    assert call_kwargs["search_queries"] == ["last train union station"]
    assert call_kwargs["max_results"] == settings.results_per_query
    assert len(results) == 2
    assert all(r.url.startswith("https://") for r in results)


def test_multi_query_call_preserves_full_search_context(settings, monkeypatch):
    recorder: dict = {}
    install_fake_parallel_module(monkeypatch, recorder)
    client = ParallelSearchClient(settings)
    queries = ["union station last train", "metrolink current schedule"]
    results = client.search(SearchCall(objective="Current rail schedule", queries=queries))
    assert recorder["search_calls"][0]["search_queries"] == queries
    assert recorder["search_calls"][0]["max_results"] == min(
        10, len(queries) * settings.results_per_query
    )
    assert all(r.search_queries == tuple(queries) for r in results)
    assert all(r.objective == "Current rail schedule" for r in results)
    assert all(r.query == " | ".join(queries) for r in results)


def test_search_failure_is_wrapped(settings, monkeypatch):
    recorder: dict = {}
    install_fake_parallel_module(monkeypatch, recorder)

    class ExplodingClient:
        def __init__(self, api_key=None, **kwargs):
            pass

        def search(self, **kwargs):
            raise RuntimeError("boom")

    import sys

    sys.modules["parallel"].Parallel = ExplodingClient
    client = ParallelSearchClient(settings)
    with pytest.raises(SearchFailure):
        client.search(SearchCall(objective="x", queries=["x"]))


def test_missing_key_raises_failure(settings):
    from dataclasses import replace

    client = ParallelSearchClient(replace(settings, parallel_api_key=None))
    with pytest.raises(SearchFailure, match="PARALLEL_API_KEY"):
        client.search(SearchCall(objective="x", queries=["x"]))


def test_normalize_evidence_preserves_urls_context_ids_and_clamps(settings):
    from datetime import datetime

    raw = [
        type(
            "R",
            (),
            {
                "query": "q1 | q2",
                "title": "T",
                "url": u,
                "excerpts": ["word " * 300],
                "publish_date": None,
                "objective": "objective",
                "search_queries": ("q1", "q2"),
            },
        )()
        for u in [
            "https://example.com/a",
            "https://example.com/a",
            "ftp://bad.example.com/x",
            "not a url",
            "https://example.com/b",
        ]
    ]
    items = normalize_evidence(raw, settings)
    urls = [i.url for i in items]
    assert urls == ["https://example.com/a", "https://example.com/b"]
    assert [i.evidence_id for i in items] == ["e1", "e2"]
    for item in items:
        assert item.retrieved_at <= datetime.now(UTC)
        assert len(item.snippet) <= settings.snippet_max_chars + 1
        assert is_valid_url(item.url)
        assert item.search_objective == "objective"
        assert item.search_queries == ["q1", "q2"]

"""Shared fakes and fixtures for SceneScout tests."""

from __future__ import annotations

import sys
from types import ModuleType, SimpleNamespace

import pytest

from scenescout.config import load_settings
from scenescout.demo_scene import DEMO_SCENE_TEXT
from scenescout.models import SceneBreakdown
from scenescout.parallel_search import RawSearchResult, SearchCall


@pytest.fixture
def settings():
    return load_settings(
        env={
            "GEMINI_API_KEY": "test-gemini-key-123",
            "PARALLEL_API_KEY": "test-parallel-key-456",
        }
    )


@pytest.fixture
def demo_scene_text() -> str:
    return DEMO_SCENE_TEXT


def make_breakdown(**overrides) -> SceneBreakdown:
    base = dict(
        scene_id="12",
        heading="EXT. UNION STATION - NIGHT",
        int_ext="EXT",
        named_locations=["Union Station"],
        time_of_day="NIGHT",
        weather_or_seasonal_dependencies=["December rain", "flooded plaza"],
        public_place_dependencies=["Metrolink terminal"],
        vehicles=["1967 Mustang"],
        animals=["pigeons"],
        crowds="scattered commuters",
        special_props=["tamale cart"],
        landmarks_brands_public_figures=["Patsaouras Plaza"],
        time_sensitive_assumptions=["Last Metrolink train departs at 10:05 PM"],
        research_questions=["Does the last train still leave at 10:05?"],
    )
    base.update(overrides)
    return SceneBreakdown(**base)


class FakeParser:
    def __init__(self, breakdown: SceneBreakdown | None = None):
        self.breakdown = breakdown or make_breakdown()
        self.calls: list[str] = []

    def parse(self, scene_text: str) -> SceneBreakdown:
        self.calls.append(scene_text)
        return self.breakdown


class FakeSearcher:
    def __init__(self, behavior: dict[str, object] | None = None):
        self.behavior = behavior or {}
        self.calls: list[SearchCall] = []

    def search(self, call: SearchCall) -> list[RawSearchResult]:
        self.calls.append(call)
        joined = " ".join(call.queries).lower()
        for needle, outcome in self.behavior.items():
            if needle.lower() in joined:
                if isinstance(outcome, Exception):
                    raise outcome
                return outcome
        return [
            RawSearchResult(
                query=call.queries[0],
                title="Transit Authority — Rail Schedules",
                url="https://example.com/transit/schedules",
                excerpts=["The last departure currently listed is 10:05 PM on weekdays."],
            ),
            RawSearchResult(
                query=call.queries[0],
                title="Station News Blog",
                url="https://example.org/blog/station-hours",
                excerpts=["Officials confirmed the east entrance reopened this spring."],
            ),
        ]


class FakeSynthesizer:
    def __init__(
        self,
        verdicts: dict[str, str] | None = None,
        claims: dict[str, str] | None = None,
    ):
        self.verdicts = verdicts or {}
        self.claims = claims or {}
        self.received_evidence: dict[str, list] = {}

    def synthesize(self, breakdown, plan, evidence_by_question) -> list:
        from scenescout.models import FactorCard

        self.received_evidence = evidence_by_question
        cards = []
        for question in plan.questions:
            evidence = evidence_by_question.get(question.id, [])
            verdict = self.verdicts.get(question.id, "supported")
            claim = self.claims.get(
                question.id,
                f"Public source currently lists details for: {question.text[:60]}",
            )
            status = {
                "supported": "CURRENT",
                "uncertain": "UNCERTAIN",
                "conflicting": "CONFLICTING",
            }[verdict]
            cards.append(
                FactorCard(
                    kind=question.kind,
                    claim=claim,
                    status=status,
                    evidence=evidence,
                    evidence_ids=[e.evidence_id for e in evidence if e.evidence_id],
                    production_note="Confirm directly before relying on this for production.",
                    question_id=question.id,
                )
            )
        return cards


def install_fake_parallel_module(monkeypatch, recorder: dict) -> None:
    class FakeParallelClient:
        def __init__(self, api_key=None, **kwargs):
            recorder["api_key"] = api_key
            recorder["init_kwargs"] = kwargs
            recorder["search_calls"] = []

        def search(self, **kwargs):
            recorder["search_calls"].append(kwargs)
            results = [
                SimpleNamespace(
                    title="Metro Press Release",
                    url="https://example.com/metro/press",
                    excerpts=["Service changes take effect next quarter."],
                    publish_date="2026-07-01",
                ),
                SimpleNamespace(
                    title="Filming Location Database",
                    url="https://example.org/locations/union-station",
                    excerpts=["Public information currently lists standard access rules."],
                    publish_date=None,
                ),
            ]
            return SimpleNamespace(results=results)

    module = ModuleType("parallel")

    class SearchFailureStub(RuntimeError):
        pass

    module.Parallel = FakeParallelClient
    module.APIConnectionError = type("APIConnectionError", (RuntimeError,), {})
    module.APIStatusError = type("APIStatusError", (RuntimeError,), {})
    monkeypatch.setitem(sys.modules, "parallel", module)
    return module

"""Scene parser schema and Gemini client behavior tests."""

from __future__ import annotations

import pytest

from scenescout.models import SceneBreakdown
from scenescout.scene_parser import GeminiSceneParser, fallback_breakdown


class FakeModels:
    def __init__(self, parsed):
        self.parsed = parsed
        self.calls: list[dict] = []

    def generate_content(self, **kwargs):
        self.calls.append(kwargs)

        class Resp:
            pass

        resp = Resp()
        resp.parsed = self.parsed
        resp.text = "raw"
        return resp


class FakeClient:
    def __init__(self, parsed):
        self.models = FakeModels(parsed)


def test_parser_returns_typed_breakdown(settings):
    payload = {
        "scene_id": "12",
        "heading": "EXT. UNION STATION - NIGHT",
        "named_locations": ["Union Station"],
        "time_sensitive_assumptions": ["Last train at 10:05 PM"],
    }
    parser = GeminiSceneParser(settings, client=FakeClient(payload))
    breakdown = parser.parse("EXT. UNION STATION - NIGHT ...")
    assert isinstance(breakdown, SceneBreakdown)
    assert breakdown.scene_id == "12"
    assert breakdown.named_locations == ["Union Station"]


def test_parser_rejects_schema_violation(settings):
    parser = GeminiSceneParser(
        settings,
        client=FakeClient({"scene_id": 123, "named_locations": "not-a-list"}),
    )
    with pytest.raises(ValueError, match="schema validation"):
        parser.parse("scene text")


def test_parser_raises_on_empty_response(settings):
    parser = GeminiSceneParser(settings, client=FakeClient(None))
    with pytest.raises(ValueError, match="no structured"):
        parser.parse("scene text")


def test_fallback_breakdown_is_stable():
    bd = fallback_breakdown("EXT. PIER - DAWN\nWaves crash.")
    assert bd.heading.startswith("EXT. PIER")
    assert bd.scene_id == "unknown"


def test_parser_requires_key_when_no_client():
    from scenescout.config import load_settings

    settings = load_settings(env={})
    with pytest.raises(RuntimeError, match="GEMINI_API_KEY"):
        GeminiSceneParser(settings)

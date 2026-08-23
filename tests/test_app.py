"""FastAPI surface tests: analyze endpoint, demo fixture, secret redaction."""

from __future__ import annotations

from fastapi.testclient import TestClient

from scenescout.app import create_app
from scenescout.config import load_settings
from scenescout.parallel_search import SearchFailure
from scenescout.pipeline import PipelineDeps, PipelineRunner
from tests.conftest import FakeParser, FakeSearcher, FakeSynthesizer


def make_client(settings, searcher=None):
    runner = PipelineRunner(
        PipelineDeps(
            parser=FakeParser(),
            searcher=searcher or FakeSearcher(),
            synthesizer=FakeSynthesizer(),
        ),
        settings,
    )
    return TestClient(create_app(settings=settings, runner_override=runner))


def test_health_reports_configured_flags():
    settings = load_settings(env={"GEMINI_API_KEY": "k1", "PARALLEL_API_KEY": "k2"})
    client = TestClient(create_app(settings=settings))
    body = client.get("/api/health").json()
    assert body == {"status": "ok", "gemini_configured": True, "parallel_configured": True}


def test_analyze_returns_brief_shape(settings):
    client = make_client(settings)
    resp = client.post(
        "/api/analyze",
        json={"screenplay": "EXT. UNION STATION - NIGHT\nRain.", "region": "Los Angeles"},
    )
    assert resp.status_code == 200
    data = resp.json()
    for key in ["scene_id", "heading", "factors", "open_questions", "disclaimer", "stats", "trace"]:
        assert key in data
    assert data["stats"]["searches_executed"] >= 1


def test_analyze_rejects_empty_screenplay(settings):
    client = make_client(settings)
    resp = client.post("/api/analyze", json={"screenplay": ""})
    assert resp.status_code == 422


def test_demo_fixture_is_stable_and_safe(client=None):
    settings = load_settings(env={})
    client = TestClient(create_app(settings=settings))
    data = client.get("/api/demo").json()
    text = data["screenplay"]
    lowered = text.lower()
    assert "ext." in lowered and "night" in lowered
    assert "december rain" in lowered
    assert "metrolink" in lowered
    assert "midnight" in lowered
    assert len(text) > 400


def test_secrets_never_leak_in_error_responses(settings):
    class LeakingSearcher(FakeSearcher):
        def search(self, call):
            raise SearchFailure(
                "parallel call failed with key test-parallel-key-456 at api.parallel.ai"
            )

    client = make_client(settings, searcher=LeakingSearcher())
    resp = client.post("/api/analyze", json={"screenplay": "INT. ROOM - DAY"})
    assert resp.status_code == 200
    assert "test-parallel-key-456" not in resp.text

    class LeakingParser(FakeParser):
        def parse(self, scene_text):
            raise ValueError("gemini rejected request from key test-gemini-key-123")

    runner = PipelineRunner(
        PipelineDeps(
            parser=LeakingParser(),
            searcher=FakeSearcher(),
            synthesizer=FakeSynthesizer(),
        ),
        settings,
    )
    client = TestClient(create_app(settings=settings, runner_override=runner))
    resp = client.post("/api/analyze", json={"screenplay": "INT. ROOM - DAY"})
    assert resp.status_code == 502
    assert "test-gemini-key-123" not in resp.text


def test_disclaimer_endpoint():
    settings = load_settings(env={})
    client = TestClient(create_app(settings=settings))
    assert "does not provide legal" in client.get("/api/disclaimer").json()["disclaimer"]


def test_index_served(settings):
    client = TestClient(create_app(settings=settings))
    html = client.get("/").text
    assert "SCENESCOUT" in html


def test_optional_access_token_fails_closed_when_configured(settings):
    from dataclasses import replace

    protected = replace(settings, access_token="judge-token")
    client = make_client(protected)
    denied = client.post("/api/analyze", json={"screenplay": "INT. ROOM - DAY"})
    assert denied.status_code == 401

    allowed = client.post(
        "/api/analyze",
        headers={"X-SceneScout-Token": "judge-token"},
        json={"screenplay": "INT. ROOM - DAY"},
    )
    assert allowed.status_code == 200


def test_per_instance_request_budget_returns_429(settings):
    from dataclasses import replace

    limited = replace(settings, requests_per_minute=1, max_concurrent_analyses=1)
    client = make_client(limited)
    assert client.post("/api/analyze", json={"screenplay": "INT. A - DAY"}).status_code == 200
    second = client.post("/api/analyze", json={"screenplay": "INT. B - DAY"})
    assert second.status_code == 429
    assert "Retry-After" in second.headers


def test_analysis_gate_enforces_concurrency_without_counting_busy_as_success():
    from scenescout.app import AnalysisGate

    gate = AnalysisGate(requests_per_minute=10, max_concurrent=1, clock=lambda: 1.0)
    acquired, _, _ = gate.try_acquire()
    assert acquired is True
    acquired2, reason2, _ = gate.try_acquire()
    assert acquired2 is False
    assert reason2 == "busy"
    gate.release()
    acquired3, _, _ = gate.try_acquire()
    assert acquired3 is True
    gate.release()


def test_health_accepts_vertex_configuration():
    settings = load_settings(
        env={
            "GOOGLE_GENAI_USE_VERTEXAI": "true",
            "GOOGLE_CLOUD_PROJECT": "demo-project",
            "PARALLEL_API_KEY": "k2",
        }
    )
    client = TestClient(create_app(settings=settings))
    assert client.get("/api/health").json()["gemini_configured"] is True

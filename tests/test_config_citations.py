"""Config redaction + citation integrity tests."""

from __future__ import annotations

import pytest

from scenescout.citations import assert_citations_intact, build_source_chips, dedupe_evidence
from scenescout.config import REDACTED, load_settings, redact
from scenescout.models import EvidenceItem, FactorCard, FactorKind, Status, utc_now


def test_load_settings_builds_redaction_map():
    settings = load_settings(env={"GEMINI_API_KEY": "abc123", "PARALLEL_API_KEY": "zzz789"})
    assert redact("call failed for abc123 owner", settings) == f"call failed for {REDACTED} owner"
    assert "zzz789" not in redact("keys zzz789 and abc123", settings)


def test_redact_noop_without_secrets():
    settings = load_settings(env={})
    text = "nothing secret here"
    assert redact(text, settings) == text


def evidence(url: str) -> EvidenceItem:
    return EvidenceItem(query="q", title="T", url=url, snippet="s", retrieved_at=utc_now())


def test_citations_integrity_rejects_bad_url():
    card = FactorCard(
        kind=FactorKind.LOCATION,
        claim="x",
        status=Status.CURRENT,
        evidence=[evidence("notaurl")],
        production_note="",
        question_id="q1",
    )
    with pytest.raises(ValueError):
        assert_citations_intact(card)


def test_citations_pass_for_valid_sources():
    card = FactorCard(
        kind=FactorKind.LOCATION,
        claim="x",
        status=Status.CURRENT,
        evidence=[evidence("https://example.com/a"), evidence("https://example.org/b")],
        production_note="",
        question_id="q1",
    )
    assert_citations_intact(card)
    chips = build_source_chips(card.evidence)
    assert [c["n"] for c in chips] == ["1", "2"]
    assert all(c["url"].startswith("https://") for c in chips)


def test_dedupe_evidence_keeps_first():
    items = [evidence("https://a.com/1"), evidence("https://a.com/1"), evidence("https://b.com/2")]
    assert [i.url for i in dedupe_evidence(items)] == ["https://a.com/1", "https://b.com/2"]


def test_vertex_ai_configuration_uses_project_and_location():
    from types import SimpleNamespace

    from scenescout.gemini_client import build_gemini_client, gemini_configured

    calls = []

    class FakeClient:
        def __init__(self, **kwargs):
            calls.append(kwargs)

    fake_genai = SimpleNamespace(Client=FakeClient)
    settings = load_settings(
        env={
            "GOOGLE_GENAI_USE_VERTEXAI": "true",
            "GOOGLE_CLOUD_PROJECT": "demo-project",
            "GOOGLE_CLOUD_LOCATION": "global",
        }
    )
    assert gemini_configured(settings) is True
    build_gemini_client(settings, fake_genai)
    assert calls == [
        {"vertexai": True, "project": "demo-project", "location": "global"}
    ]


def test_vertex_ai_requires_project():
    from types import SimpleNamespace

    from scenescout.gemini_client import build_gemini_client, gemini_configured

    fake_genai = SimpleNamespace(Client=lambda **kwargs: kwargs)
    settings = load_settings(env={"GOOGLE_GENAI_USE_VERTEXAI": "true"})
    assert gemini_configured(settings) is False
    with pytest.raises(RuntimeError, match="GOOGLE_CLOUD_PROJECT"):
        build_gemini_client(settings, fake_genai)


def test_access_token_is_redacted():
    settings = load_settings(env={"SCENESCOUT_ACCESS_TOKEN": "private-demo-token"})
    assert "private-demo-token" not in redact("bad private-demo-token", settings)

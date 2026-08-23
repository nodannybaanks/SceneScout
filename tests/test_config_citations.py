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

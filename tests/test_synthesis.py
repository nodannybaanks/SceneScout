"""Synthesis guardrail tests: statuses never hallucinate certainty."""

from __future__ import annotations

import pytest

from scenescout.models import (
    EvidenceItem,
    ResearchPlan,
    ResearchQuestion,
    Status,
    Verdict,
    utc_now,
)
from scenescout.synthesis import _parse_cards, apply_guardrails, decide_status


def ev(url: str) -> EvidenceItem:
    return EvidenceItem(
        query="q",
        title="Source",
        url=url,
        snippet="Public listing states current hours.",
        retrieved_at=utc_now(),
    )


def plan_with(question_id: str = "q1") -> ResearchPlan:
    return ResearchPlan(
        scene_id="12",
        questions=[ResearchQuestion(id=question_id, text="Is the assumption current?")],
        searches_per_question=1,
        results_per_query=4,
    )


def test_status_matrix():
    assert decide_status(Verdict.SUPPORTED, 2) == Status.CURRENT
    assert decide_status(Verdict.SUPPORTED, 1) == Status.CURRENT
    assert decide_status(Verdict.UNCERTAIN, 3) == Status.UNCERTAIN
    assert decide_status(Verdict.CONFLICTING, 2) == Status.CONFLICTING
    assert decide_status(Verdict.SUPPORTED, 0) == Status.NEEDS_CONFIRMATION
    assert decide_status(Verdict.CONFLICTING, 0) == Status.NEEDS_CONFIRMATION


def test_no_sources_never_renders_current():
    cards = apply_guardrails(
        [{"question_id": "q1", "claim": "Everything is fine", "verdict": "supported"}],
        plan_with(),
        {"q1": []},
    )
    assert cards[0].status == Status.NEEDS_CONFIRMATION
    assert not cards[0].evidence


def test_conflicting_verdict_yields_conflicting_status():
    evidence = {"q1": [ev("https://a.example.com"), ev("https://b.example.org")]}
    cards = apply_guardrails(
        [
            {
                "question_id": "q1",
                "claim": "Sources conflict on the schedule.",
                "verdict": "conflicting",
            }
        ],
        plan_with(),
        evidence,
    )
    assert cards[0].status == Status.CONFLICTING
    assert {c.url for c in cards[0].evidence} == {"https://a.example.com", "https://b.example.org"}


def test_banned_claim_is_scrubbed_in_guardrails():
    evidence = {"q1": [ev("https://ok.example.com")]}
    cards = apply_guardrails(
        [
            {
                "question_id": "q1",
                "claim": "The permit is approved for night filming.",
                "verdict": "supported",
            }
        ],
        plan_with(),
        evidence,
    )
    assert "permit is approved" not in cards[0].claim.lower()
    assert cards[0].status == Status.CURRENT


def test_invalid_evidence_urls_are_dropped():
    evidence = {"q1": [ev("https://good.example.com"), ev("javascript:alert(1)")]}
    cards = apply_guardrails(
        [{"question_id": "q1", "claim": "Listed as open.", "verdict": "supported"}],
        plan_with(),
        evidence,
    )
    assert len(cards[0].evidence) == 1
    assert cards[0].status == Status.CURRENT


def test_parse_cards_handles_list_and_dict_payloads():
    assert _parse_cards('{"cards": [{"question_id": "q9"}]}') == [{"question_id": "q9"}]
    assert _parse_cards('[{"question_id": "q1"}]') == [{"question_id": "q1"}]
    with pytest.raises(ValueError):
        _parse_cards("not json")


def test_unknown_question_ids_are_ignored():
    cards = apply_guardrails(
        [{"question_id": "ghost", "claim": "x", "verdict": "supported"}], plan_with(), {}
    )
    assert cards == []

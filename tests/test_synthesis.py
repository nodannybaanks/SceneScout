"""Synthesis guardrail tests: statuses require explicit source binding."""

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


def ev(url: str, evidence_id: str | None = None) -> EvidenceItem:
    return EvidenceItem(
        query="q",
        title="Source",
        url=url,
        snippet="Public listing states current hours.",
        retrieved_at=utc_now(),
        evidence_id=evidence_id,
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
    assert decide_status(Verdict.CONFLICTING, 1) == Status.UNCERTAIN
    assert decide_status(Verdict.SUPPORTED, 0) == Status.NEEDS_CONFIRMATION
    assert decide_status(Verdict.CONFLICTING, 0) == Status.NEEDS_CONFIRMATION


def test_supported_without_explicit_source_binding_never_renders_current():
    cards = apply_guardrails(
        [{"question_id": "q1", "claim": "Everything is fine", "verdict": "supported"}],
        plan_with(),
        {"q1": [ev("https://a.example.com", "e1")]},
    )
    assert cards[0].status == Status.NEEDS_CONFIRMATION
    assert not cards[0].evidence
    assert cards[0].evidence_ids == []


def test_no_sources_never_renders_current():
    cards = apply_guardrails(
        [
            {
                "question_id": "q1",
                "claim": "Everything is fine",
                "verdict": "supported",
                "evidence_ids": ["e1"],
            }
        ],
        plan_with(),
        {"q1": []},
    )
    assert cards[0].status == Status.NEEDS_CONFIRMATION
    assert not cards[0].evidence


def test_conflicting_verdict_requires_two_bound_sources():
    evidence = {
        "q1": [ev("https://a.example.com", "e1"), ev("https://b.example.org", "e2")]
    }
    cards = apply_guardrails(
        [
            {
                "question_id": "q1",
                "claim": "Sources conflict on the schedule.",
                "verdict": "conflicting",
                "evidence_ids": ["e1", "e2"],
            }
        ],
        plan_with(),
        evidence,
    )
    assert cards[0].status == Status.CONFLICTING
    assert cards[0].evidence_ids == ["e1", "e2"]
    assert {c.url for c in cards[0].evidence} == {
        "https://a.example.com",
        "https://b.example.org",
    }


def test_conflicting_with_only_one_bound_source_downgrades_uncertain():
    evidence = {
        "q1": [ev("https://a.example.com", "e1"), ev("https://b.example.org", "e2")]
    }
    cards = apply_guardrails(
        [
            {
                "question_id": "q1",
                "claim": "Sources conflict.",
                "verdict": "conflicting",
                "evidence_ids": ["e1"],
            }
        ],
        plan_with(),
        evidence,
    )
    assert cards[0].status == Status.UNCERTAIN
    assert cards[0].evidence_ids == ["e1"]


def test_banned_claim_is_scrubbed_in_guardrails():
    evidence = {"q1": [ev("https://ok.example.com", "e1")]}
    cards = apply_guardrails(
        [
            {
                "question_id": "q1",
                "claim": "The permit is approved for night filming.",
                "verdict": "supported",
                "evidence_ids": ["e1"],
            }
        ],
        plan_with(),
        evidence,
    )
    assert "permit is approved" not in cards[0].claim.lower()
    assert cards[0].status == Status.CURRENT


def test_invalid_or_invented_evidence_ids_are_dropped():
    evidence = {
        "q1": [
            ev("https://good.example.com", "e1"),
            ev("javascript:alert(1)", "e2"),
        ]
    }
    cards = apply_guardrails(
        [
            {
                "question_id": "q1",
                "claim": "Listed as open.",
                "verdict": "supported",
                "evidence_ids": ["e1", "e2", "e999"],
            }
        ],
        plan_with(),
        evidence,
    )
    assert len(cards[0].evidence) == 1
    assert cards[0].evidence_ids == ["e1"]
    assert cards[0].status == Status.CURRENT


def test_parse_cards_handles_list_and_dict_payloads():
    assert _parse_cards('{"cards": [{"question_id": "q9"}]}') == [{"question_id": "q9"}]
    assert _parse_cards('[{"question_id": "q1"}]') == [{"question_id": "q1"}]
    with pytest.raises(ValueError):
        _parse_cards("not json")


def test_unknown_question_ids_are_ignored():
    cards = apply_guardrails(
        [
            {
                "question_id": "ghost",
                "claim": "x",
                "verdict": "supported",
                "evidence_ids": ["e1"],
            }
        ],
        plan_with(),
        {},
    )
    assert cards == []

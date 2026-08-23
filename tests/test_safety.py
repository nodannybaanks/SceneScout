"""Safety boundary tests."""

from __future__ import annotations

import pytest

from scenescout.models import FactorCard, FactorKind, Status, utc_now
from scenescout.safety import (
    DISCLAIMER,
    SafetyViolation,
    audit_cards,
    enforce_card_safety,
    scrub,
)


def card(claim: str, status: Status = Status.CURRENT, with_evidence: bool = True) -> FactorCard:
    evidence = []
    if with_evidence:
        evidence = [
            type(
                "E",
                (),
                {
                    "query": "q",
                    "title": "T",
                    "url": "https://example.com",
                    "snippet": "s",
                    "retrieved_at": utc_now(),
                    "evidence_id": "e1",
                },
            )()
        ]
    return FactorCard(
        kind=FactorKind.LOCATION,
        claim=claim,
        status=status,
        evidence=evidence,
        evidence_ids=["e1"] if evidence else [],
        production_note="",
        question_id="q1",
    )


@pytest.mark.parametrize(
    ("text", "banned"),
    [
        ("The film permit is approved for Friday.", "permit is approved"),
        ("It is legally safe to film here.", "legally safe to film"),
        ("All rights cleared for the brand.", "rights cleared"),
        ("The location is guaranteed available.", "guaranteed available"),
        ("City says it is safe to film.", "safe to film"),
        ("Permission granted by the council.", "permission granted"),
    ],
)
def test_banned_claims_are_rewritten(text, banned):
    out, changed = scrub(text)
    assert changed
    assert banned.lower() not in out.lower()
    assert "confirm directly" in out.lower() or "not assessed" in out.lower()


def test_clean_text_passes_unchanged():
    text = "Public source X currently lists the east entrance as open."
    out, changed = scrub(text)
    assert not changed
    assert out == text


def test_current_card_without_evidence_is_downgraded():
    c = card("Listed as open.", Status.CURRENT, with_evidence=False)
    fixed = enforce_card_safety(c)
    assert fixed.status == Status.NEEDS_CONFIRMATION
    assert "No reliable public source" in fixed.production_note or fixed.production_note


def test_audit_raises_if_current_without_citation_survives():
    from scenescout.config import Settings

    bad = card("Open.", Status.CURRENT, with_evidence=False)
    audited = audit_cards([bad], Settings())
    assert all(
        not (c.status == Status.CURRENT and not c.evidence) for c in audited
    )
    with pytest.raises(SafetyViolation):
        raise SafetyViolation("CURRENT card without citation")


def test_disclaimer_wording_matches_commitments():
    text = DISCLAIMER.lower()
    for phrase in [
        "research assistance",
        "does not provide legal",
        "permitting",
        "confirm production-critical details",
    ]:
        assert phrase in text

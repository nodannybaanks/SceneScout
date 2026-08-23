"""Claim-boundary guardrails and the mandatory public disclaimer."""

from __future__ import annotations

import re

from .config import Settings
from .models import FactorCard, Status

DISCLAIMER = (
    "SceneScout provides research assistance from public sources. It does not provide "
    "legal, permitting, safety, labor, rights-clearance, or location-management advice. "
    "Confirm production-critical details with the relevant authority or professional."
)

BANNED_CLAIM_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (
        re.compile(r"\bpermit(s)? (is|are|was|were|has been|have been)? ?approved\b", re.I),
        "no permit status is confirmed; confirm directly with the relevant authority",
    ),
    (
        re.compile(r"\blegally safe to film\b", re.I),
        "legal safety is not assessed; consult a qualified professional",
    ),
    (
        re.compile(r"\brights? (are |is )?cleared?\b", re.I),
        "rights clearance is not assessed; confirm with a clearance professional",
    ),
    (
        re.compile(r"\blocation (is )?guaranteed available\b", re.I),
        "location availability is not guaranteed; confirm directly",
    ),
    (
        re.compile(r"\bsafe to film\b", re.I),
        "safety is not assessed; consult the relevant authority",
    ),
    (
        re.compile(r"\bpermission granted\b", re.I),
        "no permission status is confirmed; confirm directly with the relevant authority",
    ),
]


class SafetyViolation(RuntimeError):
    pass


def scrub(text: str) -> tuple[str, bool]:
    changed = False
    out = text
    for pattern, replacement in BANNED_CLAIM_PATTERNS:
        new = pattern.sub(replacement, out)
        if new != out:
            changed = True
            out = new
    return out, changed


def _bound_source_count(card: FactorCard) -> int:
    selected = set(card.evidence_ids)
    retained = {item.evidence_id for item in card.evidence if item.evidence_id}
    return len(selected & retained)


def enforce_card_safety(card: FactorCard) -> FactorCard:
    claim, _ = scrub(card.claim)
    note, _ = scrub(card.production_note)
    updates: dict = {"claim": claim, "production_note": note}
    bound_count = _bound_source_count(card)

    if card.status == Status.CURRENT and bound_count < 1:
        updates["status"] = Status.NEEDS_CONFIRMATION
        if not note:
            updates["production_note"] = (
                "No validated source binding was retained for this claim. Confirm directly."
            )
    elif card.status == Status.CONFLICTING and bound_count < 2:
        updates["status"] = Status.UNCERTAIN if bound_count else Status.NEEDS_CONFIRMATION
        if not note:
            updates["production_note"] = (
                "Insufficient source binding was retained to establish a traceable conflict."
            )
    return card.model_copy(update=updates)


def audit_cards(cards: list[FactorCard], settings: Settings) -> list[FactorCard]:
    audited = [enforce_card_safety(card) for card in cards]
    for card in audited:
        if card.status == Status.CURRENT and _bound_source_count(card) < 1:
            raise SafetyViolation("CURRENT card without validated evidence binding")
        if card.status == Status.CONFLICTING and _bound_source_count(card) < 2:
            raise SafetyViolation("CONFLICTING card without two validated evidence bindings")
    return audited

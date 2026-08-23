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
    (re.compile(r"\bpermit(s)? (is|are|was|were|has been|have been)? ?approved\b", re.I),
     "no permit status is confirmed; confirm directly with the relevant authority"),
    (re.compile(r"\blegally safe to film\b", re.I),
     "legal safety is not assessed; consult a qualified professional"),
    (re.compile(r"\brights? (are |is )?cleared?\b", re.I),
     "rights clearance is not assessed; confirm with a clearance professional"),
    (re.compile(r"\blocation (is )?guaranteed available\b", re.I),
     "location availability is not guaranteed; confirm directly"),
    (re.compile(r"\bsafe to film\b", re.I),
     "safety is not assessed; consult the relevant authority"),
    (re.compile(r"\bpermission granted\b", re.I),
     "no permission status is confirmed; confirm directly with the relevant authority"),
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


def enforce_card_safety(card: FactorCard) -> FactorCard:
    claim, _ = scrub(card.claim)
    note, _ = scrub(card.production_note)
    updates: dict = {"claim": claim, "production_note": note}
    if card.status == Status.CURRENT and not card.evidence:
        updates["status"] = Status.NEEDS_CONFIRMATION
        if not note:
            updates["production_note"] = "No reliable public source was retained for this."
    return card.model_copy(update=updates)


def audit_cards(cards: list[FactorCard], settings: Settings) -> list[FactorCard]:
    audited = [enforce_card_safety(card) for card in cards]
    for card in audited:
        if card.status in (Status.CURRENT,) and not card.evidence:
            raise SafetyViolation("CURRENT card without citation")
    return audited

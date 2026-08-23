"""Gemini synthesis of source-bound factor cards with deterministic guardrails."""

from __future__ import annotations

import json
from typing import Any, Protocol

from .config import Settings
from .evidence import is_valid_url
from .gemini_client import build_gemini_client
from .models import (
    EvidenceItem,
    FactorCard,
    FactorKind,
    ResearchPlan,
    SceneBreakdown,
    Status,
    Verdict,
)
from .safety import scrub

SYNTHESIS_INSTRUCTIONS = """You are a production researcher writing cited research cards.
For each research question you receive current web evidence identified as e1, e2, ... .
Rules:
- Base every claim ONLY on the provided snippets. Never add outside knowledge.
- For every claim, return evidence_ids containing ONLY the evidence
  IDs actually used for that claim.
- Never invent an evidence ID. If no snippet clearly supports the claim,
  use verdict "uncertain" and evidence_ids [].
- Use evidence-aware wording such as "Public source X currently lists...",
  "Sources conflict on...", "No reliable public answer was found.".
- If sources disagree, set verdict to "conflicting" and cite at least
  two conflicting evidence IDs when available.
- If snippets do not clearly answer the question, set verdict to "uncertain".
- Never claim permits are approved, filming is legally safe, rights are cleared,
  or a location is guaranteed available.
Return JSON:
{"cards": [{"question_id": "...", "claim": "...", "verdict": "supported|uncertain|conflicting",
"evidence_ids": ["e1"], "production_note": "..."}]}"""


class Synthesizer(Protocol):
    def synthesize(
        self,
        breakdown: SceneBreakdown,
        plan: ResearchPlan,
        evidence_by_question: dict[str, list[EvidenceItem]],
    ) -> list[FactorCard]: ...


def decide_status(verdict: Verdict, valid_evidence_count: int) -> Status:
    if valid_evidence_count == 0:
        return Status.NEEDS_CONFIRMATION
    if verdict == Verdict.CONFLICTING:
        # A conflict needs at least two retained source records to be traceable.
        return Status.CONFLICTING if valid_evidence_count >= 2 else Status.UNCERTAIN
    if verdict == Verdict.SUPPORTED:
        return Status.CURRENT
    return Status.UNCERTAIN


class GeminiSynthesizer:
    def __init__(self, settings: Settings, client: Any | None = None):
        self._settings = settings
        self._genai_types = None
        self._client = client
        if self._client is None:
            self._client = build_gemini_client(settings)
            from google.genai import types as genai_types

            self._genai_types = genai_types

    def synthesize(
        self,
        breakdown: SceneBreakdown,
        plan: ResearchPlan,
        evidence_by_question: dict[str, list[EvidenceItem]],
    ) -> list[FactorCard]:
        payload = []
        for question in plan.questions:
            items = evidence_by_question.get(question.id, [])
            payload.append(
                {
                    "question_id": question.id,
                    "question": question.text,
                    "kind": question.kind.value,
                    "evidence": [
                        {
                            "id": e.evidence_id or f"e{idx}",
                            "title": e.title,
                            "url": e.url,
                            "snippet": e.snippet,
                        }
                        for idx, e in enumerate(items, start=1)
                    ],
                }
            )
        config = (
            self._genai_types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.1,
            )
            if self._genai_types is not None
            else None
        )
        response = self._client.models.generate_content(
            model=self._settings.gemini_model,
            contents=(
                f"{SYNTHESIS_INSTRUCTIONS}\n\nSCENE: {breakdown.heading}\n"
                f"RESEARCH PAYLOAD:\n{json.dumps(payload, ensure_ascii=False)}"
            ),
            config=config,
        )
        raw = getattr(response, "text", "") or ""
        return apply_guardrails(_parse_cards(raw), plan, evidence_by_question)


def _parse_cards(raw: str) -> list[dict]:
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError("Gemini synthesis returned invalid JSON") from exc
    cards = data.get("cards") if isinstance(data, dict) else data
    return cards or []


def _valid_evidence_map(items: list[EvidenceItem]) -> dict[str, EvidenceItem]:
    result: dict[str, EvidenceItem] = {}
    for idx, item in enumerate(items, start=1):
        if not is_valid_url(item.url):
            continue
        evidence_id = item.evidence_id or f"e{idx}"
        if evidence_id in result:
            continue
        result[evidence_id] = item.model_copy(update={"evidence_id": evidence_id})
    return result


def _selected_ids(entry: dict, available: dict[str, EvidenceItem]) -> list[str]:
    raw_ids = entry.get("evidence_ids", [])
    if not isinstance(raw_ids, list):
        return []
    selected: list[str] = []
    for raw_id in raw_ids:
        evidence_id = str(raw_id)
        if evidence_id in available and evidence_id not in selected:
            selected.append(evidence_id)
    return selected


def apply_guardrails(
    parsed_cards: list[dict],
    plan: ResearchPlan,
    evidence_by_question: dict[str, list[EvidenceItem]],
    settings: Settings | None = None,
) -> list[FactorCard]:
    questions_by_id = {q.id: q for q in plan.questions}
    cards: list[FactorCard] = []
    for entry in parsed_cards:
        question_id = entry.get("question_id")
        question = questions_by_id.get(str(question_id))
        if question is None:
            continue

        available = _valid_evidence_map(evidence_by_question.get(question.id, []))
        evidence_ids = _selected_ids(entry, available)
        evidence = [available[evidence_id] for evidence_id in evidence_ids]

        try:
            verdict = Verdict(str(entry.get("verdict", Verdict.UNCERTAIN.value)))
        except ValueError:
            verdict = Verdict.UNCERTAIN
        claim, _ = scrub(str(entry.get("claim", "")))
        note, _ = scrub(str(entry.get("production_note", "")))
        status = decide_status(verdict, len(evidence))
        if not note:
            note = _default_note(status)
        cards.append(
            FactorCard(
                kind=question.kind if isinstance(question.kind, FactorKind) else FactorKind.OTHER,
                claim=claim,
                status=status,
                evidence=evidence,
                evidence_ids=evidence_ids,
                production_note=note,
                question_id=question.id,
            )
        )
    return cards


def _default_note(status: Status) -> str:
    if status == Status.NEEDS_CONFIRMATION:
        return "No reliable public answer was found. Confirm directly with the relevant authority."
    if status == Status.CONFLICTING:
        return "Sources conflict on this point. Confirm directly before relying on it."
    return "Confirm directly before relying on this for production."

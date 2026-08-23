"""Report assembly: factor cards + open questions -> final cited brief."""

from __future__ import annotations

from .models import (
    BriefStats,
    FactorCard,
    OpenQuestion,
    ResearchBrief,
    ResearchPlan,
    SceneBreakdown,
    Status,
)
from .safety import DISCLAIMER

_STATUS_ORDER = {
    Status.CONFLICTING: 0,
    Status.UNCERTAIN: 1,
    Status.NEEDS_CONFIRMATION: 2,
    Status.CURRENT: 3,
}


def collect_open_questions(
    cards: list[FactorCard],
    plan: ResearchPlan,
) -> list[OpenQuestion]:
    covered = {card.question_id for card in cards if card.question_id}
    open_qs: list[OpenQuestion] = []
    for question in plan.questions:
        if question.id not in covered:
            open_qs.append(
                OpenQuestion(
                    text=question.text,
                    reason="No evidence card was produced; needs manual research.",
                )
            )
        else:
            card = next(c for c in cards if c.question_id == question.id)
            if card.status in (Status.NEEDS_CONFIRMATION,):
                open_qs.append(
                    OpenQuestion(text=question.text, reason="No reliable public answer was found.")
                )
            elif card.status == Status.CONFLICTING:
                open_qs.append(
                    OpenQuestion(text=question.text, reason="Sources conflict; resolve directly.")
                )
    return open_qs


def build_brief(
    breakdown: SceneBreakdown,
    plan: ResearchPlan,
    factors: list[FactorCard],
    *,
    region: str | None = None,
    shoot_window: str | None = None,
    searches_executed: int = 0,
) -> ResearchBrief:
    from .models import utc_now

    sorted_cards = sorted(factors, key=lambda c: _STATUS_ORDER[c.status])
    sources = sum(len(card.evidence) for card in sorted_cards)
    resolved = sum(1 for card in sorted_cards if card.status == Status.CURRENT)
    return ResearchBrief(
        scene_id=breakdown.scene_id or "unknown",
        heading=breakdown.heading or "UNTITLED SCENE",
        region=region,
        shoot_window=shoot_window,
        generated_at=utc_now(),
        breakdown=breakdown,
        factors=sorted_cards,
        open_questions=collect_open_questions(sorted_cards, plan),
        disclaimer=DISCLAIMER,
        stats=BriefStats(
            questions_total=len(plan.questions),
            questions_completed=resolved,
            sources_retained=sources,
            searches_executed=searches_executed,
        ),
    )


def render_markdown(brief: ResearchBrief) -> str:
    lines = [
        f"# SCENE {brief.scene_id} — {brief.heading}",
        "",
    ]
    if brief.region or brief.shoot_window:
        lines.append(f"*Region: {brief.region or '—'} · Shoot window: {brief.shoot_window or '—'}*")
        lines.append("")
    for card in brief.factors:
        lines.append(f"## [{card.status.value}] {card.kind.value.upper()}")
        lines.append("")
        lines.append(card.claim)
        if card.evidence:
            lines.append("")
            for idx, ev in enumerate(card.evidence, start=1):
                lines.append(f"{idx}. [{ev.title}]({ev.url})")
        lines.append("")
        if card.production_note:
            lines.append(f"> {card.production_note}")
            lines.append("")
    if brief.open_questions:
        lines.append("## OPEN QUESTIONS")
        lines.append("")
        for oq in brief.open_questions:
            lines.append(f"- {oq.text} — _{oq.reason}_")
        lines.append("")
    lines.append(f"---\n{brief.disclaimer}")
    return "\n".join(lines)

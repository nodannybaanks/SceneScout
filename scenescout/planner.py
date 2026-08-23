"""Bounded research planning: scene factors -> capped questions and queries."""

from __future__ import annotations

from datetime import UTC, datetime

from .config import Settings
from .models import FactorKind, ResearchPlan, ResearchQuestion, SceneBreakdown


def _year_now() -> str:
    return str(datetime.now(UTC).year)


def _q(idx: int, text: str, kind: FactorKind, rationale: str) -> ResearchQuestion:
    return ResearchQuestion(id=f"q{idx}", text=text.strip(), kind=kind, rationale=rationale)


def plan_research(
    breakdown: SceneBreakdown,
    settings: Settings,
    *,
    region: str | None = None,
    shoot_window: str | None = None,
) -> ResearchPlan:
    where = region or "the filming region"
    when = shoot_window or "the planned shoot window"
    year = _year_now()
    candidates: list[ResearchQuestion] = []
    n = 0

    def add(text: str, kind: FactorKind, rationale: str) -> None:
        nonlocal n
        n += 1
        candidates.append(_q(n, text, kind, rationale))

    for loc in breakdown.named_locations[:3]:
        add(
            f"What current public information exists about filming activity at {loc} in {where}?",
            FactorKind.LOCATION,
            "named location in the scene heading",
        )
    for place in breakdown.public_place_dependencies[:2]:
        add(
            f"What are the current public operating hours and access rules for {place}?",
            FactorKind.PUBLIC_PLACE,
            "scene depends on a public place",
        )
    if breakdown.weather_or_seasonal_dependencies:
        first = breakdown.weather_or_seasonal_dependencies[0]
        add(
            f"Are there seasonal or weather constraints around {when} relevant to: {first}?",
            FactorKind.SEASON_WEATHER,
            "weather/season dependency stated in the scene",
        )
    for lm in breakdown.landmarks_brands_public_figures[:2]:
        add(
            f"What is the current public status of {lm} as of {year}?",
            FactorKind.LANDMARK_BRAND_FIGURE,
            "landmark/brand/public figure referenced",
        )
    for assumption in breakdown.time_sensitive_assumptions[:3]:
        add(
            f"Fact check: does this assumption still appear current — \"{assumption}\"?",
            FactorKind.TIME_SENSITIVE_FACT,
            "time-sensitive factual claim in the scene",
        )
    for animal in breakdown.animals[:1]:
        add(
            f"What current public guidance exists about featuring animals ({animal}) "
            f"on shoots in {where}?",
            FactorKind.ANIMAL,
            "animals present in the scene",
        )

    seen: set[str] = set()
    deduped: list[ResearchQuestion] = []
    for question in candidates:
        key = question.text.lower().strip()
        if key not in seen:
            seen.add(key)
            deduped.append(question)

    bounded = deduped[: max(1, settings.max_questions)]
    return ResearchPlan(
        scene_id=breakdown.scene_id,
        questions=bounded,
        searches_per_question=max(1, min(2, settings.searches_per_question)),
        results_per_query=max(3, min(5, settings.results_per_query)),
    )


def queries_for(question: ResearchQuestion, plan: ResearchPlan) -> list[str]:
    base = question.text
    variants = [base]
    if plan.searches_per_question > 1:
        simplified = " ".join(base.split()[:14])
        variants.append(f"{simplified} current")
    return variants[: plan.searches_per_question]

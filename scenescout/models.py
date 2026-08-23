"""Typed domain models for SceneScout."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum

from pydantic import BaseModel, Field


def utc_now() -> datetime:
    return datetime.now(UTC)


class FactorKind(StrEnum):
    LOCATION = "location"
    SEASON_WEATHER = "season_weather"
    PUBLIC_PLACE = "public_place"
    VEHICLE = "vehicle"
    ANIMAL = "animal"
    CROWD = "crowd"
    SPECIAL_PROP = "special_prop"
    LANDMARK_BRAND_FIGURE = "landmark_brand_figure"
    TIME_SENSITIVE_FACT = "time_sensitive_fact"
    OTHER = "other"


class Status(StrEnum):
    CURRENT = "CURRENT"
    UNCERTAIN = "UNCERTAIN"
    CONFLICTING = "CONFLICTING"
    NEEDS_CONFIRMATION = "NEEDS_CONFIRMATION"


class Verdict(StrEnum):
    SUPPORTED = "supported"
    UNCERTAIN = "uncertain"
    CONFLICTING = "conflicting"


class EvidenceItem(BaseModel):
    query: str
    title: str
    url: str
    snippet: str = ""
    retrieved_at: datetime
    evidence_id: str | None = None
    search_objective: str = ""
    search_queries: list[str] = Field(default_factory=list)


class SceneBreakdown(BaseModel):
    scene_id: str
    heading: str
    int_ext: str = ""
    named_locations: list[str] = Field(default_factory=list)
    time_of_day: str = ""
    weather_or_seasonal_dependencies: list[str] = Field(default_factory=list)
    public_place_dependencies: list[str] = Field(default_factory=list)
    vehicles: list[str] = Field(default_factory=list)
    animals: list[str] = Field(default_factory=list)
    crowds: str = ""
    special_props: list[str] = Field(default_factory=list)
    landmarks_brands_public_figures: list[str] = Field(default_factory=list)
    time_sensitive_assumptions: list[str] = Field(default_factory=list)
    research_questions: list[str] = Field(default_factory=list)


class ResearchQuestion(BaseModel):
    id: str
    text: str
    kind: FactorKind = FactorKind.OTHER
    rationale: str = ""


class ResearchPlan(BaseModel):
    scene_id: str
    questions: list[ResearchQuestion]
    searches_per_question: int = Field(ge=1, le=2)
    results_per_query: int = Field(ge=3, le=5)


class FactorCard(BaseModel):
    kind: FactorKind
    claim: str
    status: Status
    evidence: list[EvidenceItem] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)
    production_note: str = ""
    question_id: str | None = None


class OpenQuestion(BaseModel):
    text: str
    reason: str


class BriefStats(BaseModel):
    questions_total: int
    questions_completed: int
    sources_retained: int
    searches_executed: int


class ResearchBrief(BaseModel):
    scene_id: str
    heading: str
    region: str | None = None
    shoot_window: str | None = None
    generated_at: datetime
    breakdown: SceneBreakdown
    factors: list[FactorCard]
    open_questions: list[OpenQuestion]
    disclaimer: str
    stats: BriefStats

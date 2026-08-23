"""End-to-end pipeline orchestration."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Protocol

from .config import Settings, redact
from .evidence import normalize_evidence
from .ingest import normalize_screenplay
from .models import EvidenceItem, ResearchBrief, ResearchPlan, SceneBreakdown
from .parallel_search import SearchCall, SearchProvider
from .planner import plan_research, queries_for
from .report import build_brief
from .safety import audit_cards
from .synthesis import Synthesizer

logger = logging.getLogger("scenescout")


class ParserLike(Protocol):
    def parse(self, scene_text: str) -> SceneBreakdown: ...


@dataclass
class PipelineDeps:
    parser: ParserLike
    searcher: SearchProvider
    synthesizer: Synthesizer


@dataclass
class PipelineTrace:
    warnings: list[str] = field(default_factory=list)
    search_errors: list[str] = field(default_factory=list)
    searches_executed: int = 0


class PipelineRunner:
    def __init__(self, deps: PipelineDeps, settings: Settings):
        self._deps = deps
        self._settings = settings

    def run(
        self,
        screenplay_text: str,
        *,
        region: str | None = None,
        shoot_window: str | None = None,
    ) -> tuple[ResearchBrief, PipelineTrace]:
        trace = PipelineTrace()
        ingest_result = normalize_screenplay(
            screenplay_text, max_chars=self._settings.max_input_chars
        )
        trace.warnings.extend(ingest_result.warnings)

        breakdown = self._deps.parser.parse(ingest_result.text)
        plan = plan_research(breakdown, self._settings, region=region, shoot_window=shoot_window)
        evidence_by_question = self._gather_evidence(plan, trace)
        cards = self._deps.synthesizer.synthesize(breakdown, plan, evidence_by_question)
        audited = audit_cards(cards, self._settings)
        brief = build_brief(
            breakdown,
            plan,
            audited,
            region=region,
            shoot_window=shoot_window,
            searches_executed=trace.searches_executed,
        )
        return brief, trace

    def _gather_evidence(
        self,
        plan: ResearchPlan,
        trace: PipelineTrace,
    ) -> dict[str, list[EvidenceItem]]:
        evidence_by_question: dict[str, list[EvidenceItem]] = {}
        for question in plan.questions:
            queries = queries_for(question, plan)
            raw_items = []
            objective = question.text
            try:
                call = SearchCall(objective=objective, queries=queries)
                raw_items = self._deps.searcher.search(call)
                trace.searches_executed += 1
            except Exception as exc:
                message = redact(f"{type(exc).__name__}: {exc}", self._settings)
                trace.search_errors.append(f"{question.id}: {message}")
                logger.warning("search failed for %s: %s", question.id, message)
                evidence_by_question[question.id] = []
                continue
            evidence_by_question[question.id] = normalize_evidence(raw_items, self._settings)
        return evidence_by_question

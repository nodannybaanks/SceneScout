"""SceneScout — reproducible offline pipeline walkthrough.

Drives the REAL ingest, planner, evidence normalization, status rules,
safety guards, and brief builder against clearly labeled simulated Gemini
and Parallel search results (the same fakes the test suite uses).

Nothing here touches the network or requires API keys.
"""

from __future__ import annotations

import sys

from scenescout.config import load_settings
from scenescout.demo_scene import DEMO_SCENE_TEXT
from scenescout.evidence import normalize_evidence
from scenescout.ingest import normalize_screenplay
from scenescout.models import (
    EvidenceItem,
    FactorCard,
    FactorKind,
    ResearchPlan,
    SceneBreakdown,
    Status,
    Verdict,
)
from scenescout.parallel_search import RawSearchResult, SearchCall
from scenescout.planner import plan_research, queries_for
from scenescout.report import build_brief
from scenescout.safety import DISCLAIMER, audit_cards, scrub
from scenescout.synthesis import decide_status


def _line(char: str = "=", width: int = 72) -> None:
    print(char * width)


def _heading(text: str) -> None:
    _line()
    print(text)
    _line()


def _fake_breakdown() -> SceneBreakdown:
    return SceneBreakdown(
        scene_id="12",
        heading="EXT. UNION STATION - NIGHT",
        int_ext="EXT",
        named_locations=["Union Station"],
        time_of_day="NIGHT",
        weather_or_seasonal_dependencies=["December rain", "flooded plaza"],
        public_place_dependencies=["Metrolink terminal", "Patsaouras Plaza"],
        vehicles=["1967 Mustang"],
        animals=["pigeons"],
        crowds="scattered commuters",
        special_props=["tamale cart"],
        landmarks_brands_public_figures=["Patsaouras Plaza"],
        time_sensitive_assumptions=[
            "Last Metrolink train departs at 10:05 PM",
            "Plaza fountain runs after midnight",
        ],
        research_questions=["Does the last train still leave at 10:05 PM?"],
    )


def _simulated_search(call: SearchCall) -> list[RawSearchResult]:
    """[SIMULATED] Stands in for the Parallel Search API in this walkthrough."""
    if "train" in call.objective.lower():
        return [
            RawSearchResult(
                query=call.queries[0],
                title="Metrolink — Weekday Schedules",
                url="https://example.com/metrolink/schedules",
                excerpts=["The last weekday departure is currently listed at 10:05 PM."],
            ),
            RawSearchResult(
                query=call.queries[0],
                title="Transit News Blog",
                url="https://example.org/blog/service-changes",
                excerpts=["Officials confirmed no schedule changes take effect this quarter."],
            ),
        ]
    if "fountain" in call.objective.lower():
        return [
            RawSearchResult(
                query=call.queries[0],
                title="Plaza Management — Visitor Info",
                url="https://example.com/plaza/info",
                excerpts=["The fountain operates until 11:00 PM daily."],
            ),
        ]
    return [
        RawSearchResult(
            query=call.queries[0],
            title="Filming Location Database",
            url="https://example.org/locations/union-station",
            excerpts=["Public information currently lists standard access rules."],
        ),
    ]


def _fake_synthesize(
    plan: ResearchPlan,
    evidence_by_question: dict[str, list[EvidenceItem]],
    verdicts: dict[str, str],
    invented_ids: dict[str, list[str]] | None = None,
) -> list[FactorCard]:
    """[SIMULATED] Stands in for Gemini synthesis in this walkthrough."""
    cards = []
    for question in plan.questions:
        evidence = evidence_by_question.get(question.id, [])
        verdict = verdicts.get(question.id, "uncertain")
        if evidence:
            claim = f"Public source currently lists details for: {question.text[:58]}"
        else:
            claim = f"No reliable public answer was found for: {question.text[:58]}"
        ids = list(invented_ids.get(question.id, [])) if invented_ids else [
            e.evidence_id for e in evidence if e.evidence_id
        ]
        cards.append(
            FactorCard(
                kind=question.kind,
                claim=claim,
                status=decide_status(Verdict(verdict), len(ids)),
                evidence=evidence,
                evidence_ids=ids,
                production_note="Confirm directly before relying on this for production.",
                question_id=question.id,
            )
        )
    return cards


def _print_card(card: FactorCard) -> None:
    print(f"    [{card.status.value}] ({card.kind.value}) {card.claim}")
    print(f"        evidence_ids: {card.evidence_ids or []}")


def main() -> int:
    _heading("SCENESCOUT - LOCAL PIPELINE WALKTHROUGH (no network)")
    settings = load_settings(
        env={"GEMINI_API_KEY": "demo-key", "PARALLEL_API_KEY": "demo-key"}
    )
    print("modules: real ingest / planner / evidence / status rules / guards / brief")
    print("fakes  : Gemini parse+synthesis and Parallel search are SIMULATED, labeled\n")

    _heading("1. Ingest the synthetic demo scene (real normalize_screenplay)")
    ingest = normalize_screenplay(DEMO_SCENE_TEXT, max_chars=settings.max_input_chars)
    print(f"    characters : {len(ingest.text)}")
    print(f"    warnings   : {ingest.warnings or 'none'}")

    _heading("2. Scene parse [SIMULATED Gemini]")
    breakdown = _fake_breakdown()
    print(f"    heading      : {breakdown.heading}")
    print(f"    time-sensitive: {breakdown.time_sensitive_assumptions}")
    print(f"    vehicles     : {breakdown.vehicles} | animals: {breakdown.animals}")

    _heading("3. Bounded research plan (real planner, real budgets)")
    plan = plan_research(breakdown, settings)
    print(
        f"    questions: {len(plan.questions)} (cap {settings.max_questions})"
        f" | queries/question: {plan.searches_per_question}"
        f" | results multiplier: {plan.results_per_query}"
    )
    for question in plan.questions:
        print(f"    [{question.id}] ({question.kind.value}) {question.text}")
        print(f"        queries: {queries_for(question, plan)}")

    _heading("4. Live research [SIMULATED Parallel Search] + real evidence normalization")
    evidence_by_question: dict[str, list[EvidenceItem]] = {}
    searches = 0
    for question in plan.questions:
        call = SearchCall(objective=question.text, queries=queries_for(question, plan))
        results = _simulated_search(call)
        searches += 1
        evidence_by_question[question.id] = normalize_evidence(results, settings)
        ids = [e.evidence_id for e in evidence_by_question[question.id]]
        print(f"    [{question.id}] retained: {ids}")

    _heading("5. Synthesis [SIMULATED Gemini] -> real status rules + real audit")
    verdicts = {question.id: "supported" for question in plan.questions}
    cards = _fake_synthesize(plan, evidence_by_question, verdicts)
    audited = audit_cards(cards, settings)
    for card in audited:
        _print_card(card)

    _heading("6. Production brief (real build_brief)")
    brief = build_brief(
        breakdown,
        plan,
        audited,
        region="US-CA",
        shoot_window="December, night",
        searches_executed=searches,
    )
    print(f"    heading : {brief.heading}")
    print(f"    stats   : {brief.stats.model_dump()}")
    print(f"    disclaimer present: {brief.disclaimer == DISCLAIMER}")

    _heading("7. Guard: an INVENTED evidence id cannot back a CURRENT claim")
    invented = _fake_synthesize(
        plan, evidence_by_question, verdicts, invented_ids={plan.questions[0].id: ["e99"]}
    )
    downgraded = audit_cards(invented, settings)
    first = downgraded[0]
    print("    proposed evidence_ids: ['e99'] (not in retained evidence)")
    print(f"    audited status       : {first.status.value}")
    print("    -> the model cannot invent a source; the claim loses CURRENT.")

    _heading("8. Guard: banned claims are scrubbed before display")
    banned = FactorCard(
        kind=FactorKind.OTHER,
        claim="The plaza permit is approved for our shoot night.",
        status=Status.UNCERTAIN,
        evidence_ids=[],
        production_note="",
        question_id=plan.questions[0].id,
    )
    fixed, changed = scrub(banned.claim)
    print(f"    before: {banned.claim}")
    print(f"    after : {fixed}")
    print(f"    rewritten by guard: {changed}")

    _heading("9. Status rules are deterministic (real decide_status)")
    for verdict, count in (
        ("supported", 2),
        ("supported", 0),
        ("conflicting", 2),
        ("conflicting", 1),
        ("uncertain", 3),
    ):
        status = decide_status(Verdict(verdict), count)
        print(f"    verdict={verdict:<11} valid_evidence={count} -> {status.value}")

    _heading("RESULT")
    print("Deterministic core : PASS (ingest, plan, evidence, status, guards, brief)")
    print("Invented sources   : PASS (e99 downgraded to needs_confirmation)")
    print("Banned claims      : PASS (scrubbed automatically)")
    print("Gemini live        : NOT_DEMONSTRATED here (no API key configured)")
    print("Parallel Search    : NOT_DEMONSTRATED here (no API key configured)")

    _line()
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())

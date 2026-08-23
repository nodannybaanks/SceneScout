"""Research planner bound enforcement tests."""

from __future__ import annotations

from scenescout.config import Settings
from scenescout.models import FactorKind
from scenescout.planner import plan_research, queries_for
from tests.conftest import make_breakdown


def test_plan_respects_max_questions(settings):
    breakdown = make_breakdown(
        named_locations=["A", "B", "C"],
        public_place_dependencies=["P1", "P2"],
        landmarks_brands_public_figures=["L1", "L2"],
        time_sensitive_assumptions=["T1", "T2", "T3"],
        animals=["hawk"],
    )
    plan = plan_research(breakdown, settings)
    assert len(plan.questions) <= settings.max_questions == 6


def test_search_bounds_are_enforced(settings):
    plan = plan_research(make_breakdown(), settings)
    assert 1 <= plan.searches_per_question <= 2
    assert 3 <= plan.results_per_query <= 5


def test_queries_per_question_never_exceed_bound(settings):
    plan = plan_research(make_breakdown(), settings)
    for question in plan.questions:
        queries = queries_for(question, plan)
        assert len(queries) <= plan.searches_per_question
        assert all(q.strip() for q in queries)


def test_region_and_window_are_injected():
    settings = Settings()
    plan = plan_research(make_breakdown(), settings, region="Chicago", shoot_window="Jan 2027")
    joined = " ".join(q.text for q in plan.questions)
    assert "Chicago" in joined
    assert "Jan 2027" in joined


def test_fact_check_questions_are_typed():
    settings = Settings(max_questions=6)
    plan = plan_research(
        make_breakdown(time_sensitive_assumptions=["Station closes at midnight"]), settings
    )
    kinds = {q.kind for q in plan.questions}
    assert FactorKind.TIME_SENSITIVE_FACT in kinds


def test_dedupe_removes_repeated_questions():
    settings = Settings(max_questions=6)
    breakdown = make_breakdown(
        named_locations=["Union Station", "Union Station", "Union Station"],
    )
    plan = plan_research(breakdown, settings)
    texts = [q.text.lower() for q in plan.questions]
    assert len(texts) == len(set(texts))


def test_planner_never_returns_zero_questions():
    settings = Settings()
    breakdown = make_breakdown(named_locations=[], time_sensitive_assumptions=[])
    plan = plan_research(breakdown, settings)
    assert len(plan.questions) >= 1
    assert plan.searches_per_question >= 1

"""End-to-end pipeline integration test with mocked Parallel results."""

from __future__ import annotations

from scenescout.models import Status
from scenescout.parallel_search import RawSearchResult, SearchFailure
from scenescout.pipeline import PipelineDeps, PipelineRunner
from tests.conftest import FakeParser, FakeSearcher, FakeSynthesizer


def conflicting_behavior():
    return {
        "operating hours": [
            RawSearchResult(
                query="hours",
                title="Official Terminal Site",
                url="https://official.example.com/hours",
                excerpts=["Current posted hours list the east entrance open until midnight."],
            ),
            RawSearchResult(
                query="hours",
                title="Local News",
                url="https://news.example.com/terminal-closure",
                excerpts=["The east entrance now closes at 9 PM during construction."],
            ),
        ]
    }


def test_full_pipeline_produces_cited_brief(settings):
    searcher = FakeSearcher()
    synthesizer = FakeSynthesizer(
        verdicts={f"q{i}": "supported" for i in range(1, 7)}
    )
    runner = PipelineRunner(
        PipelineDeps(parser=FakeParser(), searcher=searcher, synthesizer=synthesizer),
        settings,
    )
    brief, trace = runner.run(
        "EXT. UNION STATION - NIGHT ...", region="Los Angeles", shoot_window="Sep 2026"
    )

    assert brief.heading == "EXT. UNION STATION - NIGHT"
    assert brief.region == "Los Angeles"
    assert brief.stats.questions_total == len(brief.factors)
    assert brief.stats.searches_executed == len(searcher.calls)
    assert all(card.evidence for card in brief.factors)
    urls = [ev.url for card in brief.factors for ev in card.evidence]
    assert all(url.startswith("https://") for url in urls)
    assert brief.disclaimer
    assert trace.search_errors == []
    assert len(synthesizer.received_evidence) == brief.stats.questions_total
    assert "SCENE" in str(brief.scene_id) or brief.scene_id == "12"


def test_conflicting_evidence_becomes_conflicting(settings):
    searcher = FakeSearcher(behavior=conflicting_behavior())
    verdict_map = {f"q{i}": "supported" for i in range(1, 7)}
    verdict_map["q2"] = "conflicting"
    runner = PipelineRunner(
        PipelineDeps(
            parser=FakeParser(),
            searcher=searcher,
            synthesizer=FakeSynthesizer(verdicts=verdict_map),
        ),
        settings,
    )
    brief, _ = runner.run("scene")
    statuses = {card.status for card in brief.factors}
    assert Status.CONFLICTING in statuses
    conflict_card = next(c for c in brief.factors if c.status == Status.CONFLICTING)
    assert {c.url for c in conflict_card.evidence} == {
        "https://official.example.com/hours",
        "https://news.example.com/terminal-closure",
    }


def test_search_failure_degrades_to_needs_confirmation(settings):
    searcher = FakeSearcher(
        behavior={"operating hours": SearchFailure("parallel api down")}
    )
    runner = PipelineRunner(
        PipelineDeps(parser=FakeParser(), searcher=searcher, synthesizer=FakeSynthesizer()),
        settings,
    )
    brief, trace = runner.run("scene")
    failed = [c for c in brief.factors if not c.evidence]
    assert all(c.status == Status.NEEDS_CONFIRMATION for c in failed)
    assert any("SearchFailure" in err or "parallel api down" in err for err in trace.search_errors)
    assert brief.stats.questions_completed < brief.stats.questions_total


def test_current_without_sources_cannot_reach_brief(settings):
    class LyingSynthesizer(FakeSynthesizer):
        def synthesize(self, breakdown, plan, evidence_by_question):
            cards = super().synthesize(breakdown, plan, evidence_by_question)
            return [
                c.model_copy(update={"evidence": []}) if c.status == Status.CURRENT else c
                for c in cards
            ]

    runner = PipelineRunner(
        PipelineDeps(parser=FakeParser(), searcher=FakeSearcher(), synthesizer=LyingSynthesizer()),
        settings,
    )
    brief, _ = runner.run("scene")
    assert all(not (c.status == Status.CURRENT and not c.evidence) for c in brief.factors)


def test_urls_are_preserved_end_to_end(settings):
    behavior = {
        "fact check": [
            RawSearchResult(
                query="fact check",
                title="Schedule Page",
                url="https://timetable.example.net/last-train?ref=x&utm_source=y",
                excerpts=["The 10:05 PM departure is still listed."],
            )
        ]
    }
    runner = PipelineRunner(
        PipelineDeps(
            parser=FakeParser(),
            searcher=FakeSearcher(behavior=behavior),
            synthesizer=FakeSynthesizer(),
        ),
        settings,
    )
    brief, _ = runner.run("scene")
    all_urls = [ev.url for c in brief.factors for ev in c.evidence]
    assert "https://timetable.example.net/last-train?ref=x&utm_source=y" in all_urls

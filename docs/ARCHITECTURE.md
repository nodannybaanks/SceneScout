# Architecture

```text
Browser (static UI)
   │  POST /api/analyze
   ▼
Cloud Run web/API — FastAPI (scenescout/app.py)
   │   ├─ optional access token
   │   └─ per-instance request + concurrency budget
   ▼
Input normalizer (ingest.py)            CRLF cleanup, length cap, heading detection
   │
   ▼
Gemini scene parser (scene_parser.py)   typed SceneBreakdown via google-genai JSON schema
   │                                    Vertex AI on Google Cloud / AI Studio locally
   ▼
Research planner (planner.py)           bounded: ≤6 questions · ≤2 search queries/question
   │
   ▼
Parallel Search API (parallel_search.py) 1 request/question with full search query set
   │
   ▼
Evidence normalizer (evidence.py)       URL validation, dedupe, snippet clamp, timestamps
   │                                    IDs e1/e2/... + full search-call provenance
   ▼
Gemini synthesis (synthesis.py)         claim + verdict + selected evidence_ids
   │
   ▼
Source-binding guardrail                reject unknown IDs; select only retained valid URLs
   │                                    CURRENT: supported + ≥1 selected source
   │                                    CONFLICTING: conflicting + ≥2 selected sources
   ▼
Safety audit (safety.py)                banned-claim scrubbing; CURRENT requires citation
   │
   ▼
Cited scene cards (report.py/models.py) ResearchBrief → production board UI
```

## Status model

| Status | Deterministic boundary |
| --- | --- |
| CURRENT | Gemini verdict is `supported` and ≥1 valid retained `evidence_id` was explicitly selected |
| UNCERTAIN | Evidence is incomplete, verdict is uncertain, or a conflict has <2 selected sources |
| CONFLICTING | Gemini verdict is `conflicting` and ≥2 valid retained evidence IDs were selected |
| NEEDS CONFIRMATION | No valid selected public evidence survives validation |

The LLM proposes the claim, verdict, and source IDs. Code then validates those IDs against the
retained evidence set and computes final status. An invented or missing source ID cannot produce
`CURRENT`.

This establishes **traceable source binding**, not formal semantic entailment. SceneScout does
not claim that code itself proves the selected snippet logically supports every word of a claim.

## Parallel provenance

A Parallel Search call may contain multiple `search_queries`. The response is treated as the
ranked result set for the **whole request**; SceneScout does not invent a per-result query origin.
Each retained evidence record therefore stores:

- the search objective;
- the full `search_queries` list;
- title / URL / excerpt; and
- retrieval timestamp.

## Runtime dependencies (AI usage)

- **Gemini** (`google-genai`) — scene parsing and cited synthesis.
  - Cloud Run: Vertex AI client (`vertexai=True`, project + location).
  - Local: AI Studio API-key client.
- **Parallel Search** (`parallel-web` SDK) — all live web research for the partner track.
- No other AI APIs are called at runtime.

## Cost / abuse boundary

The built-in request and concurrency limits are in-process and therefore **per Cloud Run
instance**. They protect a demo from trivial request loops but are not a distributed quota. A
production deployment should combine them with a gateway/shared quota and an appropriate
`--max-instances` cap. `SCENESCOUT_ACCESS_TOKEN` can optionally require an API token.

## Deployment target

Google Cloud Run (see `Dockerfile`) with Gemini through Vertex AI. Parallel credentials and any
optional access token are injected from Secret Manager; nothing sensitive is stored in the repo.

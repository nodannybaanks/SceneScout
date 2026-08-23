# Architecture

```
Browser (static UI)
   │  POST /api/analyze
   ▼
Cloud Run web/API — FastAPI (scenescout/app.py)
   │
   ▼
Input normalizer (ingest.py)            CRLF cleanup, length cap, heading detection
   │
   ▼
Gemini scene parser (scene_parser.py)   typed SceneBreakdown via google-genai JSON schema
   │
   ▼
Research planner (planner.py)           bounded: ≤6 questions · ≤2 searches each · ≤5 results retained
   │
   ▼
Parallel Search API (parallel_search.py) official parallel-web SDK → POST /v1/search
   │
   ▼
Evidence normalizer (evidence.py)       URL validation, dedupe, snippet clamp, retrieval timestamps
   │
   ▼
Gemini synthesis (synthesis.py)         claims grounded only in snippets; verdict per question
   │                                     + deterministic guardrails decide final status
   ▼
Safety audit (safety.py)                banned-claim scrubbing; CURRENT requires ≥1 citation
   │
   ▼
Cited scene cards (report.py/models.py) ResearchBrief → production board UI
```

## Status model

| Status | Meaning |
| --- | --- |
| CURRENT | ≥1 valid public source supports the claim right now |
| UNCERTAIN | Sources found but they do not clearly answer the question |
| CONFLICTING | Retained sources disagree with each other |
| NEEDS CONFIRMATION | No reliable public answer was found |

Statuses are computed deterministically from the evidence set (`decide_status`);
the LLM proposes a claim + verdict, but code has the final word. No evidence can
ever render as verified.

## Runtime dependencies (AI usage)

- **Gemini** (`google-genai`) — scene parsing and cited synthesis. Google Cloud AI.
- **Parallel Search** (`parallel-web` SDK) — all live web research. Partner track.
- No other AI APIs are called at runtime.

## Deployment target

Google Cloud Run (see `Dockerfile`). Secrets are injected as environment
variables from Secret Manager; nothing sensitive is stored in the repo.

# SceneScout

**Turn screenplay scenes into current, source-bound production-research briefs — using Gemini and live Parallel web search.**

A scene says *"the last Metrolink train leaves at 10:05"*. Will that still be true when you shoot?
SceneScout reads a screenplay scene, extracts the production factors that depend on the real
world (locations, hours, seasons, transit, landmarks, time-sensitive facts), runs a **bounded**
set of live web searches through the [Parallel Search API](https://parallel.ai), and returns a
production board of research cards with explicit source bindings.

```text
scene → questions → live research → source-bound production brief
```

> SceneScout provides research assistance from public sources. It does not provide legal,
> permitting, safety, labor, rights-clearance, or location-management advice. Confirm
> production-critical details with the relevant authority or professional.

## How it works

1. **Ingest** — paste a scene (or load the synthetic demo scene).
2. **Gemini scene parsing** — typed breakdown: locations, INT/EXT, time of day, weather,
   public places, vehicles, animals, crowds, props, landmarks, and time-sensitive assumptions.
3. **Bounded research plan** — at most 6 research questions and ≤2 search queries per question.
4. **Parallel Search API** — one bounded search request per research question, carrying that
   question's query set; retained results preserve the full search objective/query context.
5. **Gemini synthesis + source binding** — Gemini must nominate the retained evidence IDs it
   actually used (`e1`, `e2`, ...). Code rejects invented/missing IDs and computes final status.
6. **Cited scene cards** — `CURRENT / UNCERTAIN / CONFLICTING / NEEDS CONFIRMATION`, source chips,
   open questions, and the mandatory disclaimer.

A `CURRENT` card requires a `supported` verdict **and at least one valid selected evidence ID**.
A `CONFLICTING` card requires at least two valid selected evidence IDs. This gives every positive
status a traceable source binding. It is **not** a formal proof that a snippet semantically entails
the generated prose; Gemini still performs that interpretation.

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the full diagram and status rules.

## Stack

- Python 3.12+, FastAPI, Uvicorn
- Gemini via [`google-genai`](https://pypi.org/project/google-genai/)
  - Google Cloud deployment: Vertex AI backend
  - Local development: AI Studio API-key fallback
- Parallel Search via official [`parallel-web`](https://pypi.org/project/parallel-web/) SDK
- Pydantic v2 models end-to-end
- pytest + ruff; Cloud Run-ready Dockerfile

## Quickstart

```bash
git clone <this-repo>
cd SceneScout
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\Activate.ps1
pip install -e ".[dev]"

export GEMINI_API_KEY=...            # local AI Studio mode
export PARALLEL_API_KEY=...          # platform.parallel.ai key

uvicorn scenescout.app:app --reload  # http://localhost:8000
```

Never commit `.env` or key files. `.env.example` lists supported variables.

| Variable | Purpose |
| --- | --- |
| `GEMINI_API_KEY` | Local AI Studio auth; not needed in Vertex mode |
| `GOOGLE_GENAI_USE_VERTEXAI` | Set `true` to use Vertex AI |
| `GOOGLE_CLOUD_PROJECT` | Google Cloud project for Vertex AI |
| `GOOGLE_CLOUD_LOCATION` | Vertex location (default `global`) |
| `PARALLEL_API_KEY` | Parallel Search API key |
| `SCENESCOUT_ACCESS_TOKEN` | Optional bearer/header token for `/api/analyze` |
| `SCENESCOUT_REQUESTS_PER_MINUTE` | Per-instance request budget (default 8/min) |
| `SCENESCOUT_MAX_CONCURRENT_ANALYSES` | Per-instance expensive-work cap (default 2) |
| `SCENESCOUT_MAX_QUESTIONS` | Research question cap (default 6) |
| `SCENESCOUT_SEARCHES_PER_QUESTION` | Search-query count per question, 1–2 |
| `SCENESCOUT_RESULTS_PER_QUERY` | Result-budget multiplier, 3–5 |
| `SCENESCOUT_PARALLEL_MODE` | Optional Parallel mode preset |

## Abuse / cost boundary

`/api/analyze` spends external API quota. SceneScout therefore has two small in-process guards:

- a configurable requests-per-minute budget; and
- a configurable concurrent-analysis cap.

`SCENESCOUT_ACCESS_TOKEN` can additionally protect the endpoint. It is optional so a public
hackathon demo remains easy to try.

These guards are **per service instance**, not a global distributed quota. A production service
with multiple autoscaled instances should add a gateway/shared quota (for example Cloud Armor,
API Gateway, or a shared rate-limit store). The sample deploy also caps Cloud Run instances.

## Tests & lint

```bash
python -m pytest
ruff check .
```

Tests run fully offline: Gemini and Parallel are exercised through injected fakes and SDK
boundary mocks, so no API keys or network are required.

## Deploy to Cloud Run

The Cloud deployment uses `google-genai` against **Vertex AI**, so Gemini does not require an API
key in the container. Parallel remains the partner runtime dependency and should come from
Secret Manager.

```bash
gcloud run deploy scenescout \
  --source . \
  --region us-central1 \
  --allow-unauthenticated \
  --max-instances 2 \
  --set-env-vars GOOGLE_GENAI_USE_VERTEXAI=true,GOOGLE_CLOUD_PROJECT=YOUR_PROJECT,GOOGLE_CLOUD_LOCATION=global,SCENESCOUT_REQUESTS_PER_MINUTE=8,SCENESCOUT_MAX_CONCURRENT_ANALYSES=2 \
  --set-secrets PARALLEL_API_KEY=scenescout-parallel-key:latest
```

For a protected deployment, also inject `SCENESCOUT_ACCESS_TOKEN` from Secret Manager. The static
browser UI assumes the token is unset; protected deployments should call the API with
`Authorization: Bearer ...` or `X-SceneScout-Token: ...`.

## Demo material

The bundled demo scene (`GET /api/demo`) is **synthetic and original**, written for this project.
Do not add copyrighted screenplay pages to this repository.

## 2026-10-31 — newly versioned files

Commit `759141f` adds `scenescout/pipeline_demo.py`, a runnable demo of the
detection pipeline that was previously untracked.


## Provenance & license

This repository was created from scratch during the Agentic Cinema hackathon contest period;
see [docs/HACKATHON_PROVENANCE.md](docs/HACKATHON_PROVENANCE.md). MIT licensed — see [LICENSE](LICENSE).

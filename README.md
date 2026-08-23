# SceneScout

**Turn screenplay scenes into current, cited production-research briefs — using Gemini and live Parallel web search.**

A scene says *"the last Metrolink train leaves at 10:05"*. Will that still be true when you shoot?
SceneScout reads a screenplay scene, extracts the production factors that depend on the real
world (locations, hours, seasons, transit, landmarks, time-sensitive facts), runs a **bounded**
set of live web searches through the [Parallel Search API](https://parallel.ai), and returns a
production board of research cards — every "current" claim backed by a clickable source.

```
scene → questions → live research → cited production brief
```

> SceneScout provides research assistance from public sources. It does not provide legal,
> permitting, safety, labor, rights-clearance, or location-management advice. Confirm
> production-critical details with the relevant authority or professional.

## How it works

1. **Ingest** — paste a scene (or load the synthetic demo scene).
2. **Gemini scene parsing** — typed breakdown: locations, INT/EXT, time of day, weather,
   public places, vehicles, animals, crowds, props, landmarks, and time-sensitive assumptions.
3. **Bounded research plan** — at most 6 research questions, ≤2 Parallel searches each,
   3–5 results retained per query.
4. **Parallel Search API** — live web evidence with title, URL, excerpt and retrieval timestamp.
5. **Gemini synthesis + guardrails** — claims must be grounded in retained snippets; code decides status.
6. **Cited scene cards** — `CURRENT / UNCERTAIN / CONFLICTING / NEEDS CONFIRMATION`, source chips,
   open questions, and the mandatory disclaimer.

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the full diagram and status rules.

## Stack

- Python 3.12+, FastAPI, Uvicorn
- Gemini via [`google-genai`](https://pypi.org/project/google-genai/) (Google Cloud AI)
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

export GEMINI_API_KEY=...            # Google AI Studio / Vertex key
export PARALLEL_API_KEY=...          # platform.parallel.ai key

uvicorn scenescout.app:app --reload  # http://localhost:8000
```

Never commit `.env` or key files. `.env.example` lists supported variables:

| Variable | Purpose |
| --- | --- |
| `GEMINI_API_KEY` | Google AI key used by scene parser + synthesis |
| `PARALLEL_API_KEY` | Parallel Search API key |
| `SCENESCOUT_MAX_QUESTIONS` | Research question cap (default 6) |
| `SCENESCOUT_SEARCHES_PER_QUESTION` | Searches per question, 1–2 |
| `SCENESCOUT_RESULTS_PER_QUERY` | Results retained per query, 3–5 |
| `SCENESCOUT_PARALLEL_MODE` | Optional Parallel mode preset |

## Tests & lint

```bash
python -m pytest
ruff check .
```

Tests run fully offline: Gemini and Parallel are exercised through injected fakes and an SDK
boundary mock, so no API keys or network are required.

## Deploy to Cloud Run

```bash
gcloud run deploy scenescout \
  --source . \
  --region us-central1 \
  --allow-unauthenticated \
  --set-env-vars SCENESCOUT_MAX_QUESTIONS=6 \
  --set-secrets GEMINI_API_KEY=scenescout-gemini-key:latest,PARALLEL_API_KEY=scenescout-parallel-key:latest
```

## Demo material

The bundled demo scene (`GET /api/demo`) is **synthetic and original**, written for this project.
Do not add copyrighted screenplay pages to this repository.

## Provenance & license

This repository was created from scratch during the Agentic Cinema hackathon contest period;
see [docs/HACKATHON_PROVENANCE.md](docs/HACKATHON_PROVENANCE.md). MIT licensed — see [LICENSE](LICENSE).

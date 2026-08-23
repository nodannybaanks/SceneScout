# SceneScout — Hackathon Provenance Record

Contest: Agentic Cinema: The Blockbuster Hackathon — Parallel Track
Devpost: https://agentic-cinema.devpost.com/
Track: Parallel (Parallel Search API)
Repository created: August 22, 2026 (during the Contest Period)

## New-project declaration

- This repository (`SceneScout`) was created from scratch on 2026-08-22,
  during the Contest Period, specifically for this hackathon.
- It is **not** a fork, modification, or extension of any prior product,
  codebase, or private project by the entrant or anyone else.
- The Git history starts at the initial commit in this repository and has
  been preserved since creation.
- No private runtime or laboratory implementation was copied into this repo.
- All screenplay content used for demos and tests is **synthetic and original**,
  written for this project. No copyrighted script pages are included.

## Runtime integration declaration

The submitted runtime uses:

| Capability | Provider | Usage at runtime |
| --- | --- | --- |
| Scene parsing & synthesis | Google Gemini via `google-genai` | Typed scene extraction and source-bound synthesis |
| Google Cloud AI backend | Vertex AI | Cloud deployment backend for `google-genai` |
| Live web research | Parallel Search API (`parallel-web`) | Bounded per-question live search requests |
| Hosting | Google Cloud Run | Containerized web/API deployment |

For local development, the same `google-genai` integration may use an AI Studio API key. The
Cloud Run deployment path selects Vertex AI explicitly with `GOOGLE_GENAI_USE_VERTEXAI=true`.

No OpenAI, Anthropic, AWS AI, Microsoft AI, DeepSeek, NVIDIA NIM, or other non-Google AI APIs are
invoked by the SceneScout runtime. Parallel Search is the declared partner research integration.

## Evidence / claim boundary

- Parallel results are retained with URL, snippet, retrieval time, search objective, and complete
  search-query set.
- Each retained source receives a local evidence ID (`e1`, `e2`, ...).
- Gemini must select evidence IDs for each generated claim.
- Deterministic code rejects missing/invented IDs before assigning status.
- This is source-binding evidence, **not a formal semantic-entailment proof** and not legal,
  permitting, safety, labor, rights-clearance, or location-management advice.

## Secret and cost handling

- API keys live only in environment variables / Google Cloud Secret Manager.
- `.gitignore` blocks `.env`, virtual environments, caches, service-account JSON, and key files.
- `/api/analyze` has per-instance request/concurrency guards and an optional access token.
- Those in-process guards are not claimed to be a global distributed quota.

## History preservation

The Git history of this repository reflects work done inside the Contest Period on this project.
AI coding assistance was used during development; implementation, tests, documentation, and
public claims remain part of this repository's recorded development history.

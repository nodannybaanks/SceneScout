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
  been preserved unmodified since creation.
- No private runtime or laboratory implementation was copied into this repo.
- All screenplay content used for demos and tests is **synthetic and original**,
  written by the entrant for this project. No copyrighted script pages are
  included.

## AI usage declaration

Per the contest's Limitation on Artificial Intelligence Usage, the submitted
runtime uses only:

| Capability | Provider | Usage at runtime |
| --- | --- | --- |
| Scene parsing & synthesis LLM | Google Cloud — Gemini via `google-genai` | Typed scene extraction; cited synthesis |
| Live web research | Parallel Search API (`parallel-web` SDK) | Bounded per-question searches |

No OpenAI, Anthropic, AWS AI, Microsoft AI, DeepSeek, NVIDIA NIM, or other
non-Google AI APIs are invoked anywhere in the runtime. Non-AI third-party
services are limited to hosting (Google Cloud Run) and standard open-source
web frameworks (FastAPI, Uvicorn).

## Secret handling

- API keys live only in environment variables / Google Cloud Secret Manager.
- `.gitignore` blocks `.env`, service-account JSON, key files, and private
  paths. A publication audit is performed before making the repo public.

## History preservation

The full Git history of this repository reflects work done exclusively inside
the Contest Period on this project. Squash-free history is retained as
evidence of provenance.

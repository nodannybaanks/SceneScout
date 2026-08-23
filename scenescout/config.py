"""Environment-driven configuration with secret redaction helpers."""

from __future__ import annotations

import os
from dataclasses import dataclass, field

SECRET_ENV_VARS = (
    "GEMINI_API_KEY",
    "GOOGLE_API_KEY",
    "PARALLEL_API_KEY",
)

REDACTED = "***REDACTED***"


@dataclass(frozen=True)
class Settings:
    gemini_api_key: str | None = None
    google_cloud_project: str | None = None
    parallel_api_key: str | None = None
    gemini_model: str = "gemini-2.5-flash"
    max_questions: int = 6
    searches_per_question: int = 2
    results_per_query: int = 4
    max_input_chars: int = 20000
    snippet_max_chars: int = 600
    parallel_mode: str | None = None
    request_timeout_seconds: int = 120
    redaction_map: dict[str, str] = field(default_factory=dict)


def load_settings(env: dict[str, str] | None = None) -> Settings:
    env = dict(os.environ if env is None else env)
    redaction_map: dict[str, str] = {}
    for name in SECRET_ENV_VARS:
        value = env.get(name, "")
        if value:
            redaction_map[value] = REDACTED
    return Settings(
        gemini_api_key=env.get("GEMINI_API_KEY") or env.get("GOOGLE_API_KEY"),
        google_cloud_project=env.get("GOOGLE_CLOUD_PROJECT") or env.get("GOOGLE_PROJECT_ID"),
        parallel_api_key=env.get("PARALLEL_API_KEY"),
        gemini_model=env.get("SCENESCOUT_GEMINI_MODEL", "gemini-2.5-flash"),
        max_questions=int(env.get("SCENESCOUT_MAX_QUESTIONS", "6")),
        searches_per_question=int(env.get("SCENESCOUT_SEARCHES_PER_QUESTION", "2")),
        results_per_query=int(env.get("SCENESCOUT_RESULTS_PER_QUERY", "4")),
        parallel_mode=env.get("SCENESCOUT_PARALLEL_MODE") or None,
        redaction_map=redaction_map,
    )


def redact(text: str, settings: Settings) -> str:
    out = text
    for secret, placeholder in settings.redaction_map.items():
        if secret:
            out = out.replace(secret, placeholder)
    return out

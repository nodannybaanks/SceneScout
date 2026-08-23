"""Environment-driven configuration with secret redaction helpers."""

from __future__ import annotations

import os
from dataclasses import dataclass, field

SECRET_ENV_VARS = (
    "GEMINI_API_KEY",
    "GOOGLE_API_KEY",
    "PARALLEL_API_KEY",
    "SCENESCOUT_ACCESS_TOKEN",
)

REDACTED = "***REDACTED***"


def _env_bool(env: dict[str, str], *names: str, default: bool = False) -> bool:
    for name in names:
        raw = env.get(name)
        if raw is None:
            continue
        return raw.strip().lower() in {"1", "true", "yes", "on"}
    return default


@dataclass(frozen=True)
class Settings:
    gemini_api_key: str | None = None
    google_cloud_project: str | None = None
    google_cloud_location: str = "global"
    use_vertex_ai: bool = False
    parallel_api_key: str | None = None
    access_token: str | None = None
    gemini_model: str = "gemini-2.5-flash"
    max_questions: int = 6
    searches_per_question: int = 2
    results_per_query: int = 4
    max_input_chars: int = 20000
    snippet_max_chars: int = 600
    parallel_mode: str | None = None
    request_timeout_seconds: int = 120
    requests_per_minute: int = 8
    max_concurrent_analyses: int = 2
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
        google_cloud_location=env.get("GOOGLE_CLOUD_LOCATION", "global"),
        use_vertex_ai=_env_bool(
            env, "GOOGLE_GENAI_USE_VERTEXAI", "SCENESCOUT_USE_VERTEX_AI"
        ),
        parallel_api_key=env.get("PARALLEL_API_KEY"),
        access_token=env.get("SCENESCOUT_ACCESS_TOKEN") or None,
        gemini_model=env.get("SCENESCOUT_GEMINI_MODEL", "gemini-2.5-flash"),
        max_questions=int(env.get("SCENESCOUT_MAX_QUESTIONS", "6")),
        searches_per_question=int(env.get("SCENESCOUT_SEARCHES_PER_QUESTION", "2")),
        results_per_query=int(env.get("SCENESCOUT_RESULTS_PER_QUERY", "4")),
        max_input_chars=int(env.get("SCENESCOUT_MAX_INPUT_CHARS", "20000")),
        snippet_max_chars=int(env.get("SCENESCOUT_SNIPPET_MAX_CHARS", "600")),
        parallel_mode=env.get("SCENESCOUT_PARALLEL_MODE") or None,
        request_timeout_seconds=int(env.get("SCENESCOUT_REQUEST_TIMEOUT_SECONDS", "120")),
        requests_per_minute=max(1, int(env.get("SCENESCOUT_REQUESTS_PER_MINUTE", "8"))),
        max_concurrent_analyses=max(
            1, int(env.get("SCENESCOUT_MAX_CONCURRENT_ANALYSES", "2"))
        ),
        redaction_map=redaction_map,
    )


def redact(text: str, settings: Settings) -> str:
    out = text
    for secret, placeholder in settings.redaction_map.items():
        if secret:
            out = out.replace(secret, placeholder)
    return out

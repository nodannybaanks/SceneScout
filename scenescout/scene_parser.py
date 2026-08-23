"""Gemini-based typed scene extraction."""

from __future__ import annotations

from typing import Any, Protocol

from pydantic import ValidationError

from .config import Settings
from .models import SceneBreakdown

SYSTEM_INSTRUCTIONS = """You are a script supervisor preparing a production breakdown.
From the given screenplay scene text, extract a structured scene breakdown.
Identify: named locations, INT/EXT, time of day, weather or seasonal dependencies,
public-place dependencies (transit, parks, landmarks open to public), vehicles,
animals, crowds, special props, and any landmarks/brands/public figures mentioned.
Also list factual assumptions embedded in the scene that may have changed over time
(e.g. stated operating hours, transit schedules, closures).
Finally propose research questions that production staff should verify against
current public sources. Extraction is NOT confirmation of any fact.
Never state that permits are approved or that filming is legally cleared."""


class SceneParser(Protocol):
    def parse(self, scene_text: str) -> SceneBreakdown: ...


class GeminiSceneParser:
    def __init__(self, settings: Settings, client: Any | None = None):
        self._settings = settings
        self._genai_types = None
        self._client = client
        if self._client is None:
            if not settings.gemini_api_key:
                raise RuntimeError("GEMINI_API_KEY is not configured")
            from google import genai
            from google.genai import types as genai_types

            self._genai_types = genai_types
            self._client = genai.Client(api_key=settings.gemini_api_key)

    def parse(self, scene_text: str) -> SceneBreakdown:
        config = (
            self._genai_types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=SceneBreakdown,
                temperature=0.2,
            )
            if self._genai_types is not None
            else None
        )
        response = self._client.models.generate_content(
            model=self._settings.gemini_model,
            contents=f"{SYSTEM_INSTRUCTIONS}\n\nSCREENPLAY SCENE:\n{scene_text}",
            config=config,
        )
        parsed = getattr(response, "parsed", None)
        if isinstance(parsed, SceneBreakdown):
            return parsed
        if parsed is None:
            raise ValueError("Gemini returned no structured scene breakdown")
        try:
            return SceneBreakdown.model_validate(parsed)
        except ValidationError as exc:
            raise ValueError(f"Gemini breakdown failed schema validation: {exc}") from exc


def fallback_breakdown(scene_text: str) -> SceneBreakdown:
    first_line = scene_text.strip().splitlines()[0][:120] if scene_text.strip() else "UNKNOWN"
    return SceneBreakdown(scene_id="unknown", heading=first_line)

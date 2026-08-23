"""Gemini client selection for local AI Studio and Google Cloud Vertex AI."""

from __future__ import annotations

from typing import Any

from .config import Settings


def gemini_configured(settings: Settings) -> bool:
    """Return whether enough configuration exists to construct a Gemini client."""
    if settings.use_vertex_ai:
        return bool(settings.google_cloud_project)
    return bool(settings.gemini_api_key)


def build_gemini_client(settings: Settings, genai_module: Any | None = None) -> Any:
    """Build a google-genai client without silently mixing auth modes."""
    if settings.use_vertex_ai and not settings.google_cloud_project:
        raise RuntimeError(
            "GOOGLE_CLOUD_PROJECT is required when GOOGLE_GENAI_USE_VERTEXAI is enabled"
        )
    if not settings.use_vertex_ai and not settings.gemini_api_key:
        raise RuntimeError(
            "GEMINI_API_KEY is not configured; set it for local AI Studio use or enable Vertex AI"
        )

    if genai_module is None:
        from google import genai as genai_module

    if settings.use_vertex_ai:
        return genai_module.Client(
            vertexai=True,
            project=settings.google_cloud_project,
            location=settings.google_cloud_location,
        )

    return genai_module.Client(api_key=settings.gemini_api_key)

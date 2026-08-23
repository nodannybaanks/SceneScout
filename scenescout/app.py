"""FastAPI application: web UI + analyze endpoint."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .config import Settings, load_settings, redact
from .demo_scene import DEMO_SCENE_TEXT
from .parallel_search import ParallelSearchClient, SearchFailure
from .pipeline import PipelineDeps, PipelineRunner
from .safety import DISCLAIMER, SafetyViolation
from .scene_parser import GeminiSceneParser
from .synthesis import GeminiSynthesizer

logger = logging.getLogger("scenescout.app")

STATIC_DIR = Path(__file__).parent / "static"


class AnalyzeRequest(BaseModel):
    screenplay: str = Field(min_length=1)
    region: str | None = None
    shoot_window: str | None = None


@dataclass
class Runtime:
    settings: Settings

    def runner(self) -> PipelineRunner:
        parser = GeminiSceneParser(self.settings)
        searcher = ParallelSearchClient(self.settings)
        synthesizer = GeminiSynthesizer(self.settings)
        return PipelineRunner(
            PipelineDeps(parser=parser, searcher=searcher, synthesizer=synthesizer),
            self.settings,
        )


def create_app(
    settings: Settings | None = None,
    runner_override: PipelineRunner | None = None,
) -> FastAPI:
    app = FastAPI(title="SceneScout", version="0.1.0", docs_url="/api/docs")
    resolved_settings = settings or load_settings()
    app.state.settings = resolved_settings
    app.state.runner_override = runner_override

    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/api/health")
    def health() -> dict:
        return {
            "status": "ok",
            "gemini_configured": bool(resolved_settings.gemini_api_key),
            "parallel_configured": bool(resolved_settings.parallel_api_key),
        }

    @app.get("/api/demo")
    def demo() -> dict:
        return {"title": "demo_scene_union_station", "screenplay": DEMO_SCENE_TEXT}

    @app.get("/api/disclaimer")
    def disclaimer() -> dict:
        return {"disclaimer": DISCLAIMER}

    @app.post("/api/analyze")
    def analyze(request: AnalyzeRequest) -> dict:
        if app.state.runner_override is not None:
            runner = app.state.runner_override
        else:
            try:
                runner = Runtime(resolved_settings).runner()
            except RuntimeError as exc:
                raise HTTPException(
                    status_code=503, detail=redact(str(exc), resolved_settings)
                ) from exc
        try:
            brief, trace = runner.run(
                request.screenplay,
                region=request.region or None,
                shoot_window=request.shoot_window or None,
            )
        except (SearchFailure, SafetyViolation, ValueError) as exc:
            raise HTTPException(
                status_code=502, detail=redact(str(exc), resolved_settings)
            ) from exc
        except Exception as exc:
            logger.error("analysis failed: %s", redact(str(exc), resolved_settings))
            raise HTTPException(status_code=500, detail="Analysis failed unexpectedly.") from None
        result = brief.model_dump(mode="json")
        result["trace"] = {
            "warnings": trace.warnings,
            "search_errors": trace.search_errors,
        }
        return result

    return app


app = create_app()

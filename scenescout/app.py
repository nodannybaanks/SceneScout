"""FastAPI application: web UI + bounded analyze endpoint."""

from __future__ import annotations

import logging
import math
import secrets
import threading
import time
from collections import deque
from dataclasses import dataclass
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .config import Settings, load_settings, redact
from .demo_scene import DEMO_SCENE_TEXT
from .gemini_client import gemini_configured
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


class AnalysisGate:
    """Small per-process abuse guard for expensive API-backed analyses.

    This is intentionally not presented as a distributed/global quota. Multiple
    Cloud Run instances each own their own gate; production deployments needing a
    global requester budget should enforce one at a gateway/shared store as well.
    """

    def __init__(
        self,
        requests_per_minute: int,
        max_concurrent: int,
        *,
        clock=time.monotonic,
    ) -> None:
        self.requests_per_minute = max(1, requests_per_minute)
        self._clock = clock
        self._timestamps: deque[float] = deque()
        self._lock = threading.Lock()
        self._slots = threading.BoundedSemaphore(max(1, max_concurrent))

    def try_acquire(self) -> tuple[bool, str | None, int | None]:
        now = self._clock()
        with self._lock:
            while self._timestamps and now - self._timestamps[0] >= 60:
                self._timestamps.popleft()
            if len(self._timestamps) >= self.requests_per_minute:
                retry_after = max(1, math.ceil(60 - (now - self._timestamps[0])))
                return False, "rate_limit", retry_after
            if not self._slots.acquire(blocking=False):
                return False, "busy", 1
            self._timestamps.append(now)
        return True, None, None

    def release(self) -> None:
        self._slots.release()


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


def _request_token(request: Request) -> str | None:
    direct = request.headers.get("x-scenescout-token")
    if direct:
        return direct
    auth = request.headers.get("authorization", "")
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    return None


def _authorize(request: Request, settings: Settings) -> None:
    if not settings.access_token:
        return
    supplied = _request_token(request)
    if not supplied or not secrets.compare_digest(supplied, settings.access_token):
        raise HTTPException(
            status_code=401,
            detail="Invalid SceneScout access token",
            headers={"WWW-Authenticate": "Bearer"},
        )


def create_app(
    settings: Settings | None = None,
    runner_override: PipelineRunner | None = None,
) -> FastAPI:
    app = FastAPI(title="SceneScout", version="0.1.0", docs_url="/api/docs")
    resolved_settings = settings or load_settings()
    app.state.settings = resolved_settings
    app.state.runner_override = runner_override
    app.state.analysis_gate = AnalysisGate(
        resolved_settings.requests_per_minute,
        resolved_settings.max_concurrent_analyses,
    )

    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/api/health")
    def health() -> dict:
        return {
            "status": "ok",
            "gemini_configured": gemini_configured(resolved_settings),
            "parallel_configured": bool(resolved_settings.parallel_api_key),
        }

    @app.get("/api/demo")
    def demo() -> dict:
        return {"title": "demo_scene_union_station", "screenplay": DEMO_SCENE_TEXT}

    @app.get("/api/disclaimer")
    def disclaimer() -> dict:
        return {"disclaimer": DISCLAIMER}

    @app.post("/api/analyze")
    def analyze(payload: AnalyzeRequest, request: Request) -> dict:
        _authorize(request, resolved_settings)
        acquired, reason, retry_after = app.state.analysis_gate.try_acquire()
        if not acquired:
            detail = (
                "Analysis request budget exceeded for this service instance."
                if reason == "rate_limit"
                else "SceneScout is already processing its concurrent analysis limit."
            )
            raise HTTPException(
                status_code=429,
                detail=detail,
                headers={"Retry-After": str(retry_after or 1)},
            )

        try:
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
                    payload.screenplay,
                    region=payload.region or None,
                    shoot_window=payload.shoot_window or None,
                )
            except (SearchFailure, SafetyViolation, ValueError) as exc:
                raise HTTPException(
                    status_code=502, detail=redact(str(exc), resolved_settings)
                ) from exc
            except Exception as exc:
                logger.error("analysis failed: %s", redact(str(exc), resolved_settings))
                raise HTTPException(
                    status_code=500, detail="Analysis failed unexpectedly."
                ) from None
            result = brief.model_dump(mode="json")
            result["trace"] = {
                "warnings": trace.warnings,
                "search_errors": trace.search_errors,
            }
            return result
        finally:
            app.state.analysis_gate.release()

    return app


app = create_app()

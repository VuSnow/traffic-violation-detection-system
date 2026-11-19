"""The FastAPI app. Everything a route needs is in ``app.state``, made here once, so that tests can replace it."""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from tvd_review.accounts.passwords import Argon2PasswordHasher, PasswordHasher
from tvd_review.accounts.routes import router as accounts_router
from tvd_review.accounts.sessions import utc_now
from tvd_review.cameras.routes import router as cameras_router
from tvd_review.segments.routes import router as segments_router
from tvd_review.cases.routes import router as cases_router
from tvd_review.decisions.routes import router as decisions_router
from tvd_review.stats import router as stats_router
from tvd_review.db import make_engine, make_session_factory
from tvd_review.detection import build_detection
from tvd_review.detection.client import DetectionClient
from tvd_review.health import DatabaseCheck, DetectionCheck
from tvd_review.health import router as health_router
from tvd_review.settings import Settings
from tvd_review.storage import Storage


def create_app(
    settings: Settings, hasher: PasswordHasher | None = None, clock: Callable[[], datetime] = utc_now,
    detection: DetectionClient | None = None,
) -> FastAPI:
    engine = make_engine(settings.database_url)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        yield
        engine.dispose()

    # The docs live under /api, the only path nginx sends to the API (Part 10).
    app = FastAPI(
        title="TVD review API", version="1", lifespan=lifespan,
        docs_url="/api/docs", redoc_url=None, openapi_url="/api/openapi.json",
    )
    app.state.settings = settings
    app.state.engine = engine
    app.state.sessions = make_session_factory(engine)
    app.state.hasher = hasher or Argon2PasswordHasher()
    app.state.clock = clock
    app.state.detection = detection or build_detection(settings)
    app.state.storage = Storage(settings.storage_dir)
    app.state.checks = [DatabaseCheck(engine), DetectionCheck(app.state.detection)]
    app.include_router(accounts_router)
    app.include_router(health_router)
    app.include_router(cameras_router)
    app.include_router(segments_router)
    app.include_router(cases_router)
    app.include_router(decisions_router)
    app.include_router(stats_router)
    limit = settings.max_upload_mb * 2**20

    @app.middleware("http")
    async def refuse_large_uploads(request: Request, call_next):
        """A segment announced larger than the limit is refused before it is read; one without a length, while it is saved."""
        length = request.headers.get("content-length", "")
        if request.method == "POST" and request.url.path == "/api/segments" and length.isdigit() and int(length) > limit:
            return JSONResponse(status_code=413, content={"detail": f"The upload is larger than {settings.max_upload_mb} MB"})
        return await call_next(request)
    return app

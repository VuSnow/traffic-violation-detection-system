"""The FastAPI app. Everything a route needs is in ``app.state``, made here once, so that tests can replace it."""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import FastAPI

from tvd_review.accounts.passwords import Argon2PasswordHasher, PasswordHasher
from tvd_review.accounts.routes import router as accounts_router
from tvd_review.accounts.sessions import utc_now
from tvd_review.cameras.routes import router as cameras_router
from tvd_review.db import make_engine, make_session_factory
from tvd_review.detection import build_detection
from tvd_review.detection.client import DetectionClient
from tvd_review.health import DatabaseCheck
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
    app.state.checks = [DatabaseCheck(engine)]
    app.include_router(accounts_router)
    app.include_router(health_router)
    app.include_router(cameras_router)
    return app

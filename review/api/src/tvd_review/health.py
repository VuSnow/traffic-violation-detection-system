"""GET /api/health: whether the API can work. Each thing it needs is a HealthCheck, so later parts add theirs."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Literal

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import Engine, text
from tvd_review.detection.client import DetectionClient


class HealthCheck(ABC):
    name: str
    critical: bool  # True: without it the API cannot work ("failing"); False: it works, but less ("degraded")

    @abstractmethod
    def run(self) -> str:
        """"ok", or what is wrong, in a few words. Never raises."""


class DatabaseCheck(HealthCheck):
    name = "database"
    critical = True

    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    def run(self) -> str:
        try:
            with self.engine.connect() as connection:
                connection.execute(text("SELECT 1"))
        except Exception as error:  # any failure is a health problem to report, not to raise
            return f"unreachable: {type(error).__name__}"
        return "ok"


class DetectionCheck(HealthCheck):
    """The detection service. Without it segments wait, and the rest of the app works: so it is not critical."""

    name = "detection"
    critical = False

    def __init__(self, client: DetectionClient) -> None:
        self.client = client

    def run(self) -> str:
        return self.client.health()


class Health(BaseModel):
    status: Literal["ok", "degraded", "failing"]
    checks: dict[str, str]


def overall(checks: list[HealthCheck]) -> Health:
    results = {check.name: check.run() for check in checks}
    broken = [check for check in checks if results[check.name] != "ok"]
    if any(check.critical for check in broken):
        return Health(status="failing", checks=results)
    return Health(status="degraded" if broken else "ok", checks=results)


router = APIRouter(tags=["health"])


@router.get("/api/health", response_model=Health, responses={503: {"model": Health}})
def health(request: Request) -> JSONResponse:
    report = overall(request.app.state.checks)
    return JSONResponse(status_code=503 if report.status == "failing" else 200, content=report.model_dump())

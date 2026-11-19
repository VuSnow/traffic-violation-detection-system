"""What the app asks of the detection service (src/tvd/service/api.py), whatever answers it."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class ServiceCamera:
    camera_id: str
    rules: list[str]
    motion: str  # fixed, or orb for a camera that moves
    frame_size: tuple[int, int]


@dataclass(frozen=True)
class JobStatus:
    state: str  # queued, running, done or failed
    stage: str | None = None
    frames_done: int = 0
    frames_total: int = 0
    failure: str | None = None


class DetectionError(Exception):
    """The service did not answer, or failed on its side: the same call may work later."""


class Refused(Exception):
    """The service refused the request (a 4xx), for a reason that will not change by waiting."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class JobGone(Exception):
    """The service does not have the job, or its file: it deletes job folders after 7 days."""


class DetectionClient(ABC):
    @abstractmethod
    def cameras(self) -> list[ServiceCamera]: ...

    @abstractmethod
    def submit(self, video: Path, camera_id: str, recorded_at: datetime) -> str:
        """Sends a video, and returns the job's id."""

    @abstractmethod
    def job(self, job_id: str) -> JobStatus: ...

    @abstractmethod
    def records(self, job_id: str) -> list[dict[str, Any]]:
        """The records of a finished job (schema version 2, docs/event_schema.md)."""

    @abstractmethod
    def download(self, job_id: str, path: str, target: Path) -> None:
        """Copies one file of the job's folder, by its path in the records, to ``target``."""

    def health(self) -> str:
        """"ok", or what is wrong, in a few words. This default asks for the cameras; a client that can ask more says more."""
        try:
            self.cameras()
        except DetectionError as error:
            return f"unreachable: {error}"
        return "ok"

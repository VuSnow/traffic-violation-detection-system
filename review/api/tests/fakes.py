"""Test doubles of the detection service, and records shaped as it writes them. Plates are fake (TEST...)."""

from __future__ import annotations

import copy
from datetime import datetime
from pathlib import Path
from typing import Any

from tvd_review.detection.client import DetectionClient, DetectionError, JobGone, JobStatus, Refused, ServiceCamera

CAMERA_KEY = "khoa-thiet-bi-thu-nghiem"  # the test settings' camera key


class FakeDetectionClient(DetectionClient):
    """The detection service in memory. Jobs move only when a test says so; ``down`` makes every call fail as if the
    service were off; ``refusal`` makes it refuse every video with that reason."""

    def __init__(self) -> None:
        self.service_cameras = [ServiceCamera("cam-a", ["red_light"], "fixed", (1280, 720))]
        self.down = False
        self.refusal: str | None = None
        self.submitted: list[dict[str, Any]] = []
        self.jobs: dict[str, JobStatus] = {}
        self.results: dict[str, tuple[list[dict[str, Any]], dict[str, bytes]]] = {}

    def _answer(self) -> None:
        if self.down:
            raise DetectionError("ConnectError")

    def cameras(self) -> list[ServiceCamera]:
        self._answer()
        return list(self.service_cameras)

    def submit(self, video: Path, camera_id: str, recorded_at: datetime) -> str:
        self._answer()
        if self.refusal:
            raise Refused(self.refusal)
        job_id = f"job{len(self.submitted) + 1}"
        self.submitted.append({"job_id": job_id, "video": video.read_bytes(), "camera_id": camera_id, "recorded_at": recorded_at})
        self.jobs[job_id] = JobStatus("queued")
        return job_id

    def job(self, job_id: str) -> JobStatus:
        self._answer()
        if job_id not in self.jobs:
            raise JobGone(f"No job {job_id}")
        return self.jobs[job_id]

    def finish(self, job_id: str, records: list[dict[str, Any]], files: dict[str, bytes]) -> None:
        self.jobs[job_id] = JobStatus("done", None, 100, 100)
        self.results[job_id] = (records, files)

    def forget(self, job_id: str) -> None:
        """What the service does with a job after 7 days."""
        self.jobs.pop(job_id, None)
        self.results.pop(job_id, None)

    def records(self, job_id: str) -> list[dict[str, Any]]:
        self._answer()
        if job_id not in self.results:
            raise JobGone(f"No job {job_id}")
        return copy.deepcopy(self.results[job_id][0])

    def download(self, job_id: str, path: str, target: Path) -> None:
        self._answer()
        files = self.results.get(job_id, ([], {}))[1]
        if path not in files:
            raise JobGone(f"No file {path}")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(files[path])


def make_record(
    job_id: str, track: int, *, rule: str = "red_light", vehicle: str = "car", plate: str | None = "TEST1234",
    status: str = "read", roles: tuple[str, ...] = ("before", "entry", "after"), flags: list[str] | None = None,
) -> tuple[dict[str, Any], dict[str, bytes]]:
    """A record of schema version 2 as the service writes it (docs/event_schema.md), and the files it names."""
    name = f"evt-{job_id}-{rule}-f00100-t{track}"
    frames = [
        {"role": role, "frame_in_clip": index, "source_frame": 100 + index, "image": f"evidence/{name}_{role}.jpg"}
        for index, role in enumerate(roles)
    ]
    plate_path = f"plates/{name}_f00100.png" if plate else None
    record = {
        "schema_version": 2,
        "event_id": name,
        "camera_id": "cam-a",
        "video": {"video_id": job_id, "fps": 25, "width": 1280, "height": 720, "recorded_at": "2026-11-19T07:00:00+00:00"},
        "violation_type": rule,
        "track": {"tracking_session": f"{job_id}/ocsort", "track_id": track, "class_name": vehicle},
        "time": {"start_at": "2026-11-19T07:00:03+00:00", "trigger_at": "2026-11-19T07:00:05+00:00", "end_at": "2026-11-19T07:00:07+00:00"},
        "why": "Crossed the stop line while the signal was red",
        "signal_source": "camera" if rule == "red_light" else None,
        "evidence": {"clip": f"clips/{name}.mp4", "clip_frames": [50, 150], "plate_crop": plate_path, "frames": frames},
        "license_plate": {"status": status, "text": plate, "agreement": 0.9 if plate else None},
        "needs_attention": flags or [],
        "review": {"status": "pending"},
    }
    files = {f"clips/{name}.mp4": f"clip {name}".encode()}
    files.update({frame["image"]: f"image {frame['role']}".encode() for frame in frames})
    if plate_path:
        files[plate_path] = b"plate image"
    return record, files

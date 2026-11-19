"""The recorded client (design, Section 10): the detection service's results saved once, then replayed without the
service, so that the whole app runs on a laptop with no GPU and no VPN. An upload is matched to a recording by the
SHA-256 of its video; its job's progress is replayed over ``replay_seconds``."""

from __future__ import annotations

import copy
import hashlib
import json
import shutil
import time
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

from tvd_review.detection.client import DetectionClient, JobGone, JobStatus, Refused, ServiceCamera

REPLAY_FRAMES = 100


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        while chunk := source.read(1 << 20):
            digest.update(chunk)
    return digest.hexdigest()


class RecordedDetectionClient(DetectionClient):
    def __init__(self, folder: Path, replay_seconds: float = 20, clock: Callable[[], float] = time.time) -> None:
        self.folder = folder
        self.replay_seconds = replay_seconds
        self.clock = clock

    def _recordings(self) -> list[Path]:
        return sorted(path.parent for path in self.folder.glob("*/recording.json"))

    def _recording(self, job_id: str) -> tuple[Path, float]:
        """A job's recording and when it was submitted: both are in its id, so a restarted worker still knows them."""
        try:
            _, prefix, millis = job_id.split("-")
            folder = next(path for path in self._recordings() if path.name.startswith(prefix))
            return folder, int(millis) / 1000
        except (ValueError, StopIteration):
            raise JobGone(f"No recording for job {job_id}") from None

    def cameras(self) -> list[ServiceCamera]:
        cameras: dict[str, ServiceCamera] = {}
        for folder in self._recordings():
            for camera in json.loads((folder / "recording.json").read_text(encoding="utf-8"))["cameras"]:
                cameras[camera["camera_id"]] = ServiceCamera(
                    camera["camera_id"], list(camera["rules"]), camera["motion"], tuple(camera["frame_size"])
                )
        return list(cameras.values())

    def submit(self, video: Path, camera_id: str, recorded_at: datetime) -> str:
        digest = file_sha256(video)
        if not (self.folder / digest / "recording.json").is_file():
            raise Refused("No recording of this video: save one with python -m tvd_review.cli export-recording")
        return f"rec-{digest[:16]}-{int(self.clock() * 1000)}"

    def job(self, job_id: str) -> JobStatus:
        _, submitted = self._recording(job_id)
        share = (self.clock() - submitted) / self.replay_seconds
        if share >= 1:
            return JobStatus("done", None, REPLAY_FRAMES, REPLAY_FRAMES)
        return JobStatus("running", "tracking", int(share * REPLAY_FRAMES), REPLAY_FRAMES)

    def records(self, job_id: str) -> list[dict[str, Any]]:
        """The recorded events, renamed for this job: a clip sent twice gives new cases, as with the service."""
        folder, _ = self._recording(job_id)
        original = json.loads((folder / "recording.json").read_text(encoding="utf-8"))["job_id"]
        events = copy.deepcopy(json.loads((folder / "records.json").read_text(encoding="utf-8"))["events"])
        for event in events:
            event["event_id"] = event["event_id"].replace(original, job_id)
        return events

    def download(self, job_id: str, path: str, target: Path) -> None:
        folder, _ = self._recording(job_id)
        source = (folder / path).resolve()
        if folder.resolve() not in source.parents or not source.is_file():
            raise JobGone(f"No file {path} in the recording")
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)

    def health(self) -> str:
        return "ok" if self._recordings() else f"no recording in {self.folder}"

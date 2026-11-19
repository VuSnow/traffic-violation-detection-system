"""The detection service over HTTP. Its answers become this package's values and exceptions: a refusal keeps the
service's reason, which the segment then shows."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx2

from tvd_review.detection.client import DetectionClient, DetectionError, JobGone, JobStatus, Refused, ServiceCamera

LONG_SECONDS = 600.0  # an upload or a download of a large video


class HttpDetectionClient(DetectionClient):
    def __init__(self, base_url: str, transport: httpx2.BaseTransport | None = None, timeout: float = 30) -> None:
        self.http = httpx2.Client(base_url=base_url, transport=transport, timeout=timeout)

    def cameras(self) -> list[ServiceCamera]:
        return [
            ServiceCamera(camera["camera_id"], list(camera["rules"]), camera["motion"], tuple(camera["frame_size"]))
            for camera in self._send("GET", "/cameras").json()
        ]

    def submit(self, video: Path, camera_id: str, recorded_at: datetime) -> str:
        with video.open("rb") as source:
            response = self._send(
                "POST", "/jobs", files={"video": (video.name, source, "video/mp4")},
                data={"camera_id": camera_id, "recorded_at": recorded_at.isoformat()}, timeout=LONG_SECONDS,
            )
        return response.json()["job_id"]

    def job(self, job_id: str) -> JobStatus:
        data = self._send("GET", f"/jobs/{job_id}").json()
        return JobStatus(data["state"], data.get("stage"), data.get("frames_done", 0), data.get("frames_total", 0), data.get("failure"))

    def records(self, job_id: str) -> list[dict[str, Any]]:
        return self._send("GET", f"/jobs/{job_id}/records").json()["events"]

    def download(self, job_id: str, path: str, target: Path) -> None:
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            with self.http.stream("GET", f"/jobs/{job_id}/files/{path}", timeout=LONG_SECONDS) as response:
                if response.status_code >= 400:
                    response.read()
                    self._check(response)
                with target.open("wb") as out:
                    for chunk in response.iter_bytes():
                        out.write(chunk)
        except httpx2.TransportError as error:
            target.unlink(missing_ok=True)
            raise DetectionError(type(error).__name__) from error
        except BaseException:
            target.unlink(missing_ok=True)
            raise

    def health(self) -> str:
        try:
            response = self.http.get("/health")
        except httpx2.TransportError as error:
            return f"unreachable: {type(error).__name__}"
        try:
            data = response.json()
        except ValueError:
            return f"HTTP {response.status_code}"
        if data.get("status") == "ok":
            return "ok"
        problems = "; ".join(str(problem) for problem in data.get("problems", []))
        status = data.get("status") or f"HTTP {response.status_code}"
        return f"{status}: {problems}" if problems else str(status)

    def _send(self, method: str, path: str, **options: Any) -> httpx2.Response:
        try:
            response = self.http.request(method, path, **options)
        except httpx2.TransportError as error:
            raise DetectionError(type(error).__name__) from error
        self._check(response)
        return response

    @staticmethod
    def _check(response: httpx2.Response) -> None:
        if response.status_code < 400:
            return
        try:
            detail = response.json().get("detail", "")
        except ValueError:
            detail = response.text
        if not isinstance(detail, str):
            detail = json.dumps(detail, ensure_ascii=False)
        if response.status_code == 404:
            raise JobGone(detail or "not found")
        if response.status_code >= 500:
            raise DetectionError(f"HTTP {response.status_code}: {detail}")
        raise Refused(detail or f"HTTP {response.status_code}")

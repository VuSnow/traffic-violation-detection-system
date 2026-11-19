"""Saves a finished job of the detection service as a recording, for the recorded client."""

from __future__ import annotations

import json
from pathlib import Path

from tvd_review.cases.records import evidence_files
from tvd_review.detection.client import DetectionClient
from tvd_review.detection.recorded import file_sha256


def export_recording(client: DetectionClient, job_id: str, video: Path, recordings: Path) -> Path:
    """``video`` is the file the job was made from: its SHA-256 names the recording. Returns the recording's folder."""
    status = client.job(job_id)
    if status.state != "done":
        raise ValueError(f"Job {job_id} is {status.state}, not done")
    records = client.records(job_id)
    folder = recordings / file_sha256(video)
    folder.mkdir(parents=True, exist_ok=True)
    for record in records:
        for source in evidence_files(record["evidence"]):
            client.download(job_id, source, folder / source)
    (folder / "records.json").write_text(json.dumps({"schema_version": 2, "events": records}, ensure_ascii=False), encoding="utf-8")
    cameras = [
        {"camera_id": camera.camera_id, "rules": camera.rules, "motion": camera.motion, "frame_size": list(camera.frame_size)}
        for camera in client.cameras()
    ]
    recording = {"job_id": job_id, "video": video.name, "cameras": cameras}
    (folder / "recording.json").write_text(json.dumps(recording, ensure_ascii=False), encoding="utf-8")  # last: it marks a whole recording
    return folder

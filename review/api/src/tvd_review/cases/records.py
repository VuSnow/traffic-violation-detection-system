"""From the detection service's record (schema version 2, docs/event_schema.md) to a case, and its evidence files."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from tvd_review.cases.models import Case


def parse_time(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value) if value else None


def case_from_record(record: dict[str, Any], segment_id: int) -> Case:
    """A pending case. The OCR's text is kept as it came: only the review (Part 8) confirms a plate."""
    plate = record.get("license_plate") or {}
    times = record["time"]
    return Case(
        segment_id=segment_id, event_id=record["event_id"], violation_type=record["violation_type"],
        vehicle_class=record["track"]["class_name"], trigger_at=parse_time(times["trigger_at"]),
        start_at=parse_time(times.get("start_at")), end_at=parse_time(times.get("end_at")), why=record["why"],
        needs_attention=list(record.get("needs_attention", [])), signal_source=record.get("signal_source"),
        ocr_status=plate.get("status", "not_attempted"), ocr_text=plate.get("text"), ocr_agreement=plate.get("agreement"),
        status="pending", evidence={}, record=record,
    )


def evidence_files(evidence: dict[str, Any]) -> dict[str, str]:
    """The files to copy, as {path in the service's job folder: name in the case folder}. The names are the
    contract's EvidenceFileName: clip.mp4, <role>.jpg and plate.png."""
    files = {}
    if evidence.get("clip"):
        files[evidence["clip"]] = "clip.mp4"
    for frame in evidence.get("frames", []):
        files[frame["image"]] = f"{frame['role']}.jpg"
    if evidence.get("plate_crop"):
        files[evidence["plate_crop"]] = "plate.png"
    return files


def stored_evidence(evidence: dict[str, Any]) -> dict[str, Any]:
    """What a case keeps of its evidence: the names of its files in its folder, by kind."""
    return {
        "clip": "clip.mp4" if evidence.get("clip") else None,
        "frames": [{"role": frame["role"], "file": f"{frame['role']}.jpg"} for frame in evidence.get("frames", [])],
        "plate": "plate.png" if evidence.get("plate_crop") else None,
    }

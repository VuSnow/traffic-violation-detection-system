"""The case bodies Part 7 needs: a case's summary, in a segment's page. The whole case comes in Part 8."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from tvd_review.cases.models import Case

ViolationType = Literal["red_light", "wrong_way"]
CaseStatus = Literal["pending", "approved", "rejected", "decided"]
PlateStatus = Literal["read", "uncertain", "unreadable", "no_plate_found", "not_attempted"]
THUMBNAIL_ROLES = ("entry", "estimated_entry", "after", "before", "first_seen")  # the moment of the violation first


def file_url(case_id: int, name: str) -> str:
    return f"/api/cases/{case_id}/files/{name}"


def thumbnail_url(case: Case) -> str | None:
    """The image a list shows for a case; None once its evidence is deleted."""
    files = {frame["role"]: frame["file"] for frame in case.evidence.get("frames", [])}
    role = next((role for role in THUMBNAIL_ROLES if role in files), None)
    return file_url(case.id, files[role]) if role else None


class CaseSummary(BaseModel):
    id: int
    segment_id: int
    camera_id: str
    camera_name: str
    violation_type: ViolationType
    vehicle_class: str
    trigger_at: datetime
    status: CaseStatus
    plate: str | None  # the confirmed plate; null until approved
    ocr_status: PlateStatus
    ocr_text: str | None  # only a suggestion unless ocr_status is read
    needs_attention: list[str]
    thumbnail_url: str | None

    @classmethod
    def of(cls, case: Case) -> CaseSummary:
        return cls(
            id=case.id, segment_id=case.segment_id, camera_id=case.segment.camera_id, camera_name=case.segment.camera.name,
            violation_type=case.violation_type, vehicle_class=case.vehicle_class, trigger_at=case.trigger_at,
            status=case.status, plate=case.plate, ocr_status=case.ocr_status, ocr_text=case.ocr_text,
            needs_attention=list(case.needs_attention), thumbnail_url=thumbnail_url(case),
        )

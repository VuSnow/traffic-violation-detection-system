"""The case bodies Part 7 needs: a case's summary, in a segment's page. The whole case comes in Part 8."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from tvd_review.cases.models import Case, CaseEvent
from tvd_review.accounts.schemas import AccountRef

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


class EvidenceFrameOut(BaseModel):
    role: Literal["before", "entry", "after", "estimated_entry", "first_seen"]
    url: str


class EvidenceOut(BaseModel):
    deleted: bool  # true once the case was rejected and its files deleted
    clip_url: str | None
    frames: list[EvidenceFrameOut]
    plate_url: str | None

    @classmethod
    def of(cls, case: Case) -> EvidenceOut:
        evidence = case.evidence
        if evidence.get("deleted"):
            return cls(deleted=True, clip_url=None, frames=[], plate_url=None)
        return cls(
            deleted=False,
            clip_url=file_url(case.id, evidence["clip"]) if evidence.get("clip") else None,
            frames=[EvidenceFrameOut(role=frame["role"], url=file_url(case.id, frame["file"])) for frame in evidence.get("frames", [])],
            plate_url=file_url(case.id, evidence["plate"]) if evidence.get("plate") else None,
        )


class DecisionRef(BaseModel):
    id: int
    number: str


class CaseOut(CaseSummary):
    """A whole case. It never holds owner data; its decision is null for an officer."""

    event_id: str
    start_at: datetime | None
    end_at: datetime | None
    why: str
    signal_source: Literal["camera", "simulated_overlay"] | None
    ocr_agreement: float | None
    plate_source: Literal["ocr", "reviewer"] | None
    notes: str | None
    reject_reason: str | None
    reviewer: AccountRef | None
    reviewed_at: datetime | None
    evidence: EvidenceOut
    decision: DecisionRef | None

    @classmethod
    def of(cls, case: Case, decision: DecisionRef | None = None) -> CaseOut:  # type: ignore[override]
        return cls(
            **CaseSummary.of(case).model_dump(), event_id=case.event_id, start_at=case.start_at, end_at=case.end_at,
            why=case.why, signal_source=case.signal_source, ocr_agreement=case.ocr_agreement, plate_source=case.plate_source,
            notes=case.notes, reject_reason=case.reject_reason,
            reviewer=AccountRef.model_validate(case.reviewer) if case.reviewer else None, reviewed_at=case.reviewed_at,
            evidence=EvidenceOut.of(case), decision=decision,
        )


class CasePage(BaseModel):
    items: list[CaseSummary]
    total: int
    page: int
    page_size: int


class ApproveRequest(BaseModel):
    plate: str = Field(min_length=1, max_length=20)  # as typed: normalised by the API, 5 to 12 characters
    notes: str | None = Field(default=None, max_length=1000)


class RejectRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=1000)


class PlateRequest(BaseModel):
    plate: str = Field(min_length=1, max_length=20)


class CaseEventOut(BaseModel):
    id: int
    kind: Literal["approved", "rejected", "plate_changed", "decision_issued"]
    actor: AccountRef
    data: dict[str, Any]
    at: datetime

    @classmethod
    def of(cls, event: CaseEvent) -> CaseEventOut:
        return cls(id=event.id, kind=event.kind, actor=AccountRef.model_validate(event.actor), data=event.data, at=event.at)

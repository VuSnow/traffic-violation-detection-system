"""The bodies of the segment routes, as the contract names them."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from tvd_review.accounts.schemas import AccountRef
from tvd_review.segments.models import Segment
from tvd_review.cases.schemas import CaseSummary

SegmentState = Literal["received", "queued", "processing", "importing", "done", "failed"]


class SegmentOut(BaseModel):
    id: int
    camera_id: str
    camera_name: str
    recorded_at: datetime
    original_filename: str
    size_bytes: int
    submitted_via: Literal["web", "device"]
    submitted_by: AccountRef | None
    state: SegmentState
    stage: str | None
    progress: float | None  # frames done over frames in the video, while processing
    failure: str | None
    case_count: int
    created_at: datetime
    finished_at: datetime | None

    @classmethod
    def of(cls, segment: Segment) -> SegmentOut:
        processing = segment.state == "processing"
        return cls(
            id=segment.id, camera_id=segment.camera_id, camera_name=segment.camera.name, recorded_at=segment.recorded_at,
            original_filename=segment.original_filename, size_bytes=segment.size_bytes, submitted_via=segment.submitted_via,
            submitted_by=AccountRef.model_validate(segment.submitter) if segment.submitter else None,
            state=segment.state, stage=segment.stage if processing else None,
            progress=min(segment.frames_done / segment.frames_total, 1.0) if processing and segment.frames_total else None,
            failure=segment.failure, case_count=segment.case_count, created_at=segment.created_at,
            finished_at=segment.finished_at,
        )


class SegmentDetail(SegmentOut):
    cases: list[CaseSummary]


class SegmentPage(BaseModel):
    items: list[SegmentOut]
    total: int
    page: int
    page_size: int

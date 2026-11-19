"""POST /api/segments, and the segment pages (Task 7)."""

from __future__ import annotations

import mimetypes
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import func, select

from tvd_review.cameras.models import Camera
from tvd_review.cases.models import Case
from tvd_review.cases.schemas import CaseSummary
from tvd_review.dependencies import AuthorityOrDevice, CurrentUser, Db
from tvd_review.detection.client import DetectionClient, DetectionError
from tvd_review.schemas import ErrorMessage
from tvd_review.segments.models import Segment
from tvd_review.segments.schemas import SegmentDetail, SegmentOut, SegmentPage, SegmentState
from tvd_review.storage import EmptyUpload, TooLarge

router = APIRouter(tags=["segments"])


def errors(*codes: int) -> dict[int | str, dict[str, object]]:
    return {code: {"model": ErrorMessage} for code in codes}


def detection_has(detection: DetectionClient, camera_id: str) -> bool:
    """Whether the detection service has the camera. When it does not answer, the segment is accepted and waits
    (design, Section 6.1); the service checks the camera itself when the worker sends it."""
    try:
        return any(camera.camera_id == camera_id for camera in detection.cameras())
    except DetectionError:
        return True


@router.post("/api/segments", status_code=status.HTTP_202_ACCEPTED, response_model=SegmentOut, responses=errors(401, 403, 413, 422))
def upload_segment(
    request: Request, db: Db, submitter: AuthorityOrDevice, video: Annotated[UploadFile, File()],
    camera_id: Annotated[str, Form()], recorded_at: Annotated[datetime, Form()],
) -> SegmentOut:
    """Stores the video and answers at once: the worker sends it to the detection service."""
    state = request.app.state
    if recorded_at.tzinfo is None:
        raise HTTPException(422, "recorded_at needs its time zone, e.g. 2026-11-19T14:30:00+07:00")
    camera = db.get(Camera, camera_id)
    if camera is None or not camera.active:
        raise HTTPException(422, f"No active camera {camera_id!r} in the app")
    if not detection_has(state.detection, camera_id):
        raise HTTPException(422, f"The detection service has no camera {camera_id!r}")
    segment = Segment(
        camera_id=camera_id, recorded_at=recorded_at, original_filename=(video.filename or "video.mp4")[:255],
        submitted_via="web" if submitter else "device", submitted_by=submitter.id if submitter else None,
        state="received", created_at=state.clock(),
    )
    db.add(segment)
    db.flush()  # gives the segment its id, which names its folder
    relative = state.storage.segment_video(segment.id, segment.original_filename)
    try:
        segment.size_bytes = state.storage.save(video.file, relative, state.settings.max_upload_mb * 2**20)
    except (TooLarge, EmptyUpload) as error:
        state.storage.delete_folder(f"segments/{segment.id}")
        db.rollback()
        if isinstance(error, TooLarge):
            raise HTTPException(413, f"The upload is larger than {state.settings.max_upload_mb} MB") from None
        raise HTTPException(422, "The upload is empty") from None
    segment.video_path = relative
    db.commit()
    return SegmentOut.of(segment)


@router.get("/api/segments", response_model=SegmentPage, responses=errors(401))
def list_segments(
    db: Db, user: CurrentUser, camera_id: str | None = None, state: SegmentState | None = None,
    page: Annotated[int, Query(ge=1)] = 1, page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> SegmentPage:
    """Newest first."""
    query = select(Segment)
    if camera_id:
        query = query.where(Segment.camera_id == camera_id)
    if state:
        query = query.where(Segment.state == state)
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    segments = db.scalars(
        query.order_by(Segment.created_at.desc(), Segment.id.desc()).offset((page - 1) * page_size).limit(page_size)
    ).all()
    return SegmentPage(items=[SegmentOut.of(segment) for segment in segments], total=total, page=page, page_size=page_size)


@router.get("/api/segments/{segment_id}", response_model=SegmentDetail, responses=errors(401, 404))
def get_segment(segment_id: int, db: Db, user: CurrentUser) -> SegmentDetail:
    segment = db.get(Segment, segment_id)
    if segment is None:
        raise HTTPException(404, f"No segment {segment_id}")
    cases = db.scalars(select(Case).where(Case.segment_id == segment_id).order_by(Case.trigger_at, Case.id)).all()
    return SegmentDetail(**SegmentOut.of(segment).model_dump(), cases=[CaseSummary.of(case) for case in cases])


@router.get("/api/segments/{segment_id}/video", responses=errors(401, 404))
def get_segment_video(segment_id: int, request: Request, db: Db, user: CurrentUser) -> FileResponse:
    """The video as it came. FileResponse answers range requests, so the browser can seek."""
    segment = db.get(Segment, segment_id)
    path = request.app.state.storage.path(segment.video_path) if segment and segment.video_path else None
    if path is None or not path.is_file():
        raise HTTPException(404, f"No video for segment {segment_id}")
    return FileResponse(path, media_type=mimetypes.guess_type(path.name)[0] or "application/octet-stream")

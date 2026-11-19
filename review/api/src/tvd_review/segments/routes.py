"""POST /api/segments, and the segment pages (Task 7)."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile, status

from tvd_review.cameras.models import Camera
from tvd_review.dependencies import AuthorityOrDevice, Db
from tvd_review.detection.client import DetectionClient, DetectionError
from tvd_review.schemas import ErrorMessage
from tvd_review.segments.models import Segment
from tvd_review.segments.schemas import SegmentOut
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

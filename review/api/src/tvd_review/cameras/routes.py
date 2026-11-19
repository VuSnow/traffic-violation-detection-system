"""GET /api/cameras: the app's cameras, with what the detection service knows of each."""

from __future__ import annotations

from fastapi import APIRouter, Request
from sqlalchemy import select

from tvd_review.cameras.models import Camera
from tvd_review.cameras.schemas import CameraOut
from tvd_review.dependencies import CurrentUser, Db
from tvd_review.detection.client import DetectionError, ServiceCamera
from tvd_review.schemas import ErrorMessage

router = APIRouter(tags=["cameras"])


def describe(camera: Camera, service: ServiceCamera | None) -> CameraOut:
    return CameraOut(
        camera_id=camera.camera_id, name=camera.name, location=camera.location, active=camera.active,
        in_detection=service is not None, rules=service.rules if service else [],
        motion=service.motion if service else None, frame_size=list(service.frame_size) if service else None,
    )


@router.get("/api/cameras", response_model=list[CameraOut], responses={401: {"model": ErrorMessage}})
def list_cameras(request: Request, db: Db, user: CurrentUser) -> list[CameraOut]:
    """When the detection service does not answer, every camera is listed as not in it."""
    try:
        known = {camera.camera_id: camera for camera in request.app.state.detection.cameras()}
    except DetectionError:
        known = {}
    cameras = db.scalars(select(Camera).order_by(Camera.camera_id)).all()
    return [describe(camera, known.get(camera.camera_id)) for camera in cameras]

"""The cameras table, made to match a YAML file (review/config/cameras.yaml)."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from tvd_review.cameras.models import Camera


class CameraEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    camera_id: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=128)
    location: str = Field(min_length=1, max_length=256)


class CamerasFile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cameras: list[CameraEntry]


def load_cameras(db: Session, entries: list[CameraEntry]) -> list[str]:
    """New cameras are added and known ones updated. A camera missing from the file is deactivated, never deleted:
    its segments still name it. One report line per change."""
    lines = []
    for entry in entries:
        camera = db.get(Camera, entry.camera_id)
        if camera is None:
            db.add(Camera(camera_id=entry.camera_id, name=entry.name, location=entry.location, active=True))
            lines.append(f"added {entry.camera_id}")
        else:
            camera.name, camera.location, camera.active = entry.name, entry.location, True
            lines.append(f"updated {entry.camera_id}")
    listed = {entry.camera_id for entry in entries}
    missing = select(Camera).where(Camera.camera_id.not_in(sorted(listed)), Camera.active).order_by(Camera.camera_id)
    for camera in db.scalars(missing):
        camera.active = False
        lines.append(f"deactivated {camera.camera_id}")
    db.commit()
    return lines

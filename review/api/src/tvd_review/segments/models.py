"""A segment: one video a camera sent, and its way through the detection service (design, Section 6.2)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from tvd_review.accounts.models import User
from tvd_review.cameras.models import Camera
from tvd_review.db import Base

STATES = ("received", "queued", "processing", "importing", "done", "failed")
IN_PROGRESS = ("received", "queued", "processing", "importing")


class Segment(Base):
    __tablename__ = "segments"
    __table_args__ = (
        CheckConstraint("state IN ('received', 'queued', 'processing', 'importing', 'done', 'failed')", name="state_known"),
        CheckConstraint("submitted_via IN ('web', 'device')", name="submitted_via_known"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    camera_id: Mapped[str] = mapped_column(ForeignKey("review.cameras.camera_id"), index=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))  # the first frame, with its time zone
    original_filename: Mapped[str] = mapped_column(String(255))  # as sent, for people; the file itself has a safe name
    video_path: Mapped[str] = mapped_column(String(512), default="")  # relative to the storage folder
    size_bytes: Mapped[int] = mapped_column(BigInteger, default=0)
    submitted_via: Mapped[str] = mapped_column(String(8))  # web (the simulator page) or device (the camera key)
    submitted_by: Mapped[int | None] = mapped_column(ForeignKey("review.users.id", ondelete="SET NULL"))
    state: Mapped[str] = mapped_column(String(16), default="received", index=True)
    stage: Mapped[str | None] = mapped_column(String(32))  # the detection service's stage while processing
    frames_done: Mapped[int] = mapped_column(Integer, default=0)
    frames_total: Mapped[int] = mapped_column(Integer, default=0)
    service_job_id: Mapped[str | None] = mapped_column(String(64))
    failure: Mapped[str | None] = mapped_column(Text)
    case_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    camera: Mapped[Camera] = relationship(lazy="joined")
    submitter: Mapped[User | None] = relationship(lazy="joined")

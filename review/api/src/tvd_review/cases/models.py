"""A case: one candidate violation from the detection service, and its review (design, Sections 6.3 and 8.1).
Part 7 imports cases as pending; the review columns are filled by Part 8."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, Float, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from tvd_review.accounts.models import User
from tvd_review.db import Base
from tvd_review.segments.models import Segment

STATUSES = ("pending", "approved", "rejected", "decided")
EVENT_KINDS = ("approved", "rejected", "plate_changed", "decision_issued")


class Case(Base):
    __tablename__ = "cases"
    __table_args__ = (
        CheckConstraint("status IN ('pending', 'approved', 'rejected', 'decided')", name="status_known"),
        CheckConstraint("violation_type IN ('red_light', 'wrong_way')", name="violation_type_known"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    segment_id: Mapped[int] = mapped_column(ForeignKey("review.segments.id"), index=True)
    event_id: Mapped[str] = mapped_column(String(160), unique=True)  # the service's id: an event is imported once
    violation_type: Mapped[str] = mapped_column(String(16))
    vehicle_class: Mapped[str] = mapped_column(String(16))  # the detector's class: car, motorcycle, bus, truck, bicycle
    trigger_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    start_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    end_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    why: Mapped[str] = mapped_column(Text)
    needs_attention: Mapped[list[str]] = mapped_column(JSONB, default=list)
    signal_source: Mapped[str | None] = mapped_column(String(32))
    ocr_status: Mapped[str] = mapped_column(String(16))
    ocr_text: Mapped[str | None] = mapped_column(String(32))
    ocr_agreement: Mapped[float | None] = mapped_column(Float)
    plate: Mapped[str | None] = mapped_column(String(12))  # the confirmed plate, normalised (Part 8)
    plate_source: Mapped[str | None] = mapped_column(String(8))
    status: Mapped[str] = mapped_column(String(16), default="pending", index=True)
    reviewer_id: Mapped[int | None] = mapped_column(ForeignKey("review.users.id", ondelete="SET NULL"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    notes: Mapped[str | None] = mapped_column(Text)
    reject_reason: Mapped[str | None] = mapped_column(Text)
    evidence: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)  # the names of its files in its folder
    record: Mapped[dict[str, Any]] = mapped_column(JSONB)  # the service's whole record: settings, models, versions

    segment: Mapped[Segment] = relationship(lazy="joined")
    reviewer: Mapped[User | None] = relationship(lazy="joined")


class CaseEvent(Base):
    """One act on a case, for audit (design, Section 6.3): who, when, what, and its data."""

    __tablename__ = "case_events"
    __table_args__ = (CheckConstraint("kind IN ('approved', 'rejected', 'plate_changed', 'decision_issued')", name="kind_known"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("review.cases.id"), index=True)
    actor_id: Mapped[int] = mapped_column(ForeignKey("review.users.id"))
    kind: Mapped[str] = mapped_column(String(16))
    data: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    actor: Mapped[User] = relationship(lazy="joined")

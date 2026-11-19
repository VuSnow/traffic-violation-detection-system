"""The review acts on a case (design, Section 6.3). Each changes the case only from the state it expects, in one
UPDATE, so that a second authority acting on the same case gets Conflict; each is logged in case_events."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Any

from sqlalchemy import update
from sqlalchemy.orm import Session

from tvd_review.accounts.models import User
from tvd_review.cases.models import Case, CaseEvent
from tvd_review.plates import normalize_plate, plate_error
from tvd_review.storage import Storage


class Conflict(Exception):
    """Not allowed in the case's current state (409)."""


class Invalid(Exception):
    """A value the review cannot accept (422)."""


def transition(db: Session, case_id: int, allowed: Sequence[str], values: dict[str, Any]) -> bool:
    """Applies ``values`` if the case is still in one of the ``allowed`` statuses; False if another act came first."""
    result = db.execute(update(Case).where(Case.id == case_id, Case.status.in_(allowed)).values(**values))
    return result.rowcount == 1


def log(db: Session, case: Case, user: User, kind: str, data: dict[str, Any], at: datetime) -> None:
    db.add(CaseEvent(case_id=case.id, actor_id=user.id, kind=kind, data=data, at=at))


def checked_plate(text: str) -> str:
    error = plate_error(text)
    if error:
        raise Invalid(error)
    return normalize_plate(text)


def plate_source(case: Case, plate: str) -> str:
    """ocr when the confirmed plate is a text the OCR was sure of; reviewer otherwise (docs/event_schema.md)."""
    return "ocr" if case.ocr_status == "read" and normalize_plate(case.ocr_text or "") == plate else "reviewer"


def approve(db: Session, case: Case, user: User, plate_text: str, notes: str | None, now: datetime) -> Case:
    if case.vehicle_class == "bicycle":
        raise Invalid("A bicycle has no plate: the case can only be rejected")
    plate = checked_plate(plate_text)
    notes = (notes or "").strip() or None
    source = plate_source(case, plate)
    values = {"status": "approved", "plate": plate, "plate_source": source, "notes": notes, "reviewer_id": user.id, "reviewed_at": now}
    if not transition(db, case.id, ("pending",), values):
        raise Conflict("The case is not pending")
    log(db, case, user, "approved", {"plate": plate, "plate_source": source, "notes": notes}, now)
    db.commit()
    db.refresh(case)
    return case


def reject(db: Session, case: Case, user: User, reason: str, now: datetime, storage: Storage) -> Case:
    """Rejects a pending case, or withdraws an approved one. The vehicle is cleared: its evidence files are deleted,
    and the case keeps its event, reviewer, time and reason."""
    reason = reason.strip()
    if not reason:
        raise Invalid("A reason is needed")
    from_status = case.status
    values = {"status": "rejected", "reject_reason": reason, "reviewer_id": user.id, "reviewed_at": now, "evidence": {"deleted": True}}
    if not transition(db, case.id, ("pending", "approved"), values):
        raise Conflict("The case is already rejected or decided")
    log(db, case, user, "rejected", {"reason": reason, "from_status": from_status}, now)
    db.commit()
    storage.delete_folder(f"cases/{case.id}")
    db.refresh(case)
    return case


def correct_plate(db: Session, case: Case, user: User, plate_text: str, now: datetime) -> Case:
    plate = checked_plate(plate_text)
    before = case.plate
    if not transition(db, case.id, ("approved",), {"plate": plate, "plate_source": plate_source(case, plate)}):
        raise Conflict("The plate can be corrected only while the case is approved")
    log(db, case, user, "plate_changed", {"before": before, "after": plate}, now)
    db.commit()
    db.refresh(case)
    return case

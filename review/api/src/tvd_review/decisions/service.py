"""Issuing a decision (design, Section 6.5): numbered per year in Vietnam, a copy of everything it says, never edited."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from tvd_review.accounts.models import User
from tvd_review.cases.models import Case, CaseEvent
from tvd_review.cases.review import Conflict, Invalid, transition
from tvd_review.decisions.models import Decision, FineRule
from tvd_review.decisions.rules import legal_bases
from tvd_review.registry.lookup import look_up
from tvd_review.times import VIETNAM

NUMBER_LOCK = 8_100_000  # PostgreSQL advisory lock keys: NUMBER_LOCK + year, so one decision of a year is numbered at a time


def issue_decision(db: Session, case: Case, user: User, amount: int, now: datetime) -> Decision:
    if case.status != "approved":
        raise Conflict("Only an approved case can be decided")
    found = look_up(db, case)
    if not found.found or found.fine_rule is None:
        raise Conflict("The case has no registered owner, or no fine rule applies to it")
    rule = db.get(FineRule, found.fine_rule.id)
    if not rule.min_amount <= amount <= rule.max_amount:
        raise Invalid(f"The amount must be from {rule.min_amount} to {rule.max_amount} dong")
    year = now.astimezone(VIETNAM).year
    db.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": NUMBER_LOCK + year})
    if not transition(db, case.id, ("approved",), {"status": "decided"}):
        raise Conflict("The case is no longer approved")
    sequence = (db.scalar(select(func.max(Decision.sequence)).where(Decision.year == year)) or 0) + 1
    camera = case.segment.camera
    decision = Decision(
        number=f"{sequence}/QĐ-XPHC", year=year, sequence=sequence, case_id=case.id, issuer_id=user.id, issued_at=now,
        issuer={"full_name": user.full_name, "title": user.title, "unit": user.unit},
        owner=found.owner.model_dump(mode="json"), vehicle=found.vehicle.model_dump(mode="json"),
        violation={
            "case_id": case.id, "event_id": case.event_id, "violation_type": case.violation_type, "description": rule.description,
            "trigger_at": case.trigger_at.isoformat(), "camera_id": camera.camera_id, "camera_name": camera.name,
            "location": camera.location, "plate": case.plate,
        },
        fine_rule_id=rule.id, provision=rule.provision, amount=amount, legal_bases=legal_bases(db),
    )
    db.add(decision)
    db.flush()
    event = {"decision_id": decision.id, "number": decision.number, "amount": amount}
    db.add(CaseEvent(case_id=case.id, actor_id=user.id, kind="decision_issued", data=event, at=now))
    db.commit()
    return decision

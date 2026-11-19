"""GET /api/cases/{case_id}/files/{name}: one evidence file, once the session is checked (design, Section 8.5).
Part 8 adds the review routes here."""

from __future__ import annotations

from datetime import date
from typing import Annotated, Any, Literal

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import FileResponse
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from tvd_review.accounts.models import Role, User
from tvd_review.cases.models import Case
from tvd_review.cases.schemas import CaseOut, CasePage, CaseStatus, CaseSummary, DecisionRef, ViolationType
from tvd_review.decisions.models import Decision
from tvd_review.dependencies import CurrentUser, Db
from tvd_review.plates import normalize_plate
from tvd_review.schemas import ErrorMessage, error_responses
from tvd_review.segments.models import Segment
from tvd_review.times import vietnam_day
from collections.abc import Callable

from tvd_review.cases.models import CaseEvent
from tvd_review.cases.review import Conflict, Invalid, approve, correct_plate, reject
from tvd_review.cases.schemas import ApproveRequest, CaseEventOut, PlateRequest, RejectRequest
from tvd_review.dependencies import Authority
from tvd_review.registry.lookup import OwnerLookupOut, look_up

router = APIRouter(tags=["cases"])

EvidenceFileName = Literal["clip.mp4", "before.jpg", "entry.jpg", "after.jpg", "estimated_entry.jpg", "first_seen.jpg", "plate.png"]
MEDIA_TYPES = {".mp4": "video/mp4", ".jpg": "image/jpeg", ".png": "image/png"}


def kept_files(evidence: dict[str, Any]) -> set[str]:
    names = {evidence.get("clip"), evidence.get("plate"), *(frame["file"] for frame in evidence.get("frames", []))}
    return {name for name in names if name}


@router.get("/api/cases/{case_id}/files/{name}", responses={401: {"model": ErrorMessage}, 404: {"model": ErrorMessage}})
def case_file(case_id: int, name: EvidenceFileName, request: Request, db: Db, user: CurrentUser) -> FileResponse:
    """FileResponse answers range requests, so the browser can seek in the clip."""
    storage = request.app.state.storage
    case = db.get(Case, case_id)
    path = storage.path(storage.case_file(case_id, name))
    if case is None or name not in kept_files(case.evidence) or not path.is_file():
        raise HTTPException(404, f"Case {case_id} has no file {name}")
    return FileResponse(path, media_type=MEDIA_TYPES[path.suffix])


def found_case(db: Session, case_id: int) -> Case:
    case = db.get(Case, case_id)
    if case is None:
        raise HTTPException(404, f"No case {case_id}")
    return case


def decision_ref(db: Session, case: Case, user: User) -> DecisionRef | None:
    """A case's decision, for the authority only: for an officer it is always null (contract)."""
    if user.role != Role.AUTHORITY:
        return None
    decision = db.scalar(select(Decision).where(Decision.case_id == case.id))
    return DecisionRef(id=decision.id, number=decision.number) if decision else None


@router.get("/api/cases", response_model=CasePage, responses=error_responses(401))
def list_cases(
    db: Db, user: CurrentUser, status: CaseStatus | None = None, violation_type: ViolationType | None = None,
    camera_id: str | None = None, date_from: date | None = None, date_to: date | None = None, q: str | None = None,
    page: Annotated[int, Query(ge=1)] = 1, page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> CasePage:
    """Newest trigger first. Days are Vietnam's; ``q`` is part of a plate, confirmed or read, compared normalised."""
    query = select(Case)
    if status:
        query = query.where(Case.status == status)
    if violation_type:
        query = query.where(Case.violation_type == violation_type)
    if camera_id:
        query = query.where(Case.segment.has(Segment.camera_id == camera_id))
    if date_from:
        query = query.where(vietnam_day(Case.trigger_at) >= date_from)
    if date_to:
        query = query.where(vietnam_day(Case.trigger_at) <= date_to)
    text = normalize_plate(q or "")
    if text:
        read = func.regexp_replace(func.upper(func.coalesce(Case.ocr_text, "")), "[^A-Z0-9]", "", "g")
        query = query.where(or_(Case.plate.contains(text), read.contains(text)))
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    cases = db.scalars(query.order_by(Case.trigger_at.desc(), Case.id.desc()).offset((page - 1) * page_size).limit(page_size)).all()
    return CasePage(items=[CaseSummary.of(case) for case in cases], total=total, page=page, page_size=page_size)


@router.get("/api/cases/{case_id}", response_model=CaseOut, responses=error_responses(401, 404))
def get_case(case_id: int, db: Db, user: CurrentUser) -> CaseOut:
    case = found_case(db, case_id)
    return CaseOut.of(case, decision_ref(db, case, user))


def acting(act: Callable[[], Case]) -> Case:
    """Runs a review act, its refusals answered as 409 and 422."""
    try:
        return act()
    except Conflict as error:
        raise HTTPException(409, str(error)) from None
    except Invalid as error:
        raise HTTPException(422, str(error)) from None


ACT_ERRORS = error_responses(401, 403, 404, 409, 422)


@router.post("/api/cases/{case_id}/approve", response_model=CaseOut, responses=ACT_ERRORS)
def approve_case(case_id: int, body: ApproveRequest, request: Request, db: Db, user: Authority) -> CaseOut:
    case = found_case(db, case_id)
    return CaseOut.of(acting(lambda: approve(db, case, user, body.plate, body.notes, request.app.state.clock())))


@router.post("/api/cases/{case_id}/reject", response_model=CaseOut, responses=ACT_ERRORS)
def reject_case(case_id: int, body: RejectRequest, request: Request, db: Db, user: Authority) -> CaseOut:
    """Rejects a pending case, or withdraws an approved one; the evidence files are deleted."""
    state = request.app.state
    case = found_case(db, case_id)
    return CaseOut.of(acting(lambda: reject(db, case, user, body.reason, state.clock(), state.storage)))


@router.put("/api/cases/{case_id}/plate", response_model=CaseOut, responses=ACT_ERRORS)
def correct_case_plate(case_id: int, body: PlateRequest, request: Request, db: Db, user: Authority) -> CaseOut:
    case = found_case(db, case_id)
    return CaseOut.of(acting(lambda: correct_plate(db, case, user, body.plate, request.app.state.clock())))


@router.get("/api/cases/{case_id}/events", response_model=list[CaseEventOut], responses=error_responses(401, 404))
def case_events(case_id: int, db: Db, user: CurrentUser) -> list[CaseEventOut]:
    """The case's audit trail, oldest first. An officer learns that a decision was issued, by whom and when, never
    its number or amount: decisions are the authority's (design, Section 7)."""
    found_case(db, case_id)
    events = db.scalars(select(CaseEvent).where(CaseEvent.case_id == case_id).order_by(CaseEvent.at, CaseEvent.id)).all()
    shown = [CaseEventOut.of(event) for event in events]
    if user.role == Role.AUTHORITY:
        return shown
    return [event.model_copy(update={"data": {}}) if event.kind == "decision_issued" else event for event in shown]


@router.get("/api/cases/{case_id}/owner", response_model=OwnerLookupOut, responses=error_responses(401, 403, 404, 409))
def case_owner(case_id: int, db: Db, user: Authority) -> OwnerLookupOut:
    """The register's answer for the case's confirmed plate: for the authority only (design, Section 6.4)."""
    case = found_case(db, case_id)
    try:
        return look_up(db, case)
    except Conflict as error:
        raise HTTPException(409, str(error)) from None

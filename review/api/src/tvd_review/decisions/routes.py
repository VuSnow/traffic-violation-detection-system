"""GET /api/fine-rules, and the decision routes (Task 8)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Request, status
from sqlalchemy import func, select

from tvd_review.cases.models import Case
from tvd_review.cases.review import Conflict, Invalid
from tvd_review.decisions.models import Decision, FineRule
from tvd_review.decisions.schemas import DecisionOut, DecisionPage, DecisionRequest, DecisionSummaryOut, FineRuleOut
from tvd_review.decisions.service import issue_decision
from tvd_review.dependencies import Authority, Db
from tvd_review.schemas import error_responses

router = APIRouter(tags=["decisions"])


@router.get("/api/fine-rules", response_model=list[FineRuleOut], responses=error_responses(401, 403))
def list_fine_rules(db: Db, user: Authority) -> list[FineRuleOut]:
    rules = db.scalars(select(FineRule).order_by(FineRule.violation_type, FineRule.vehicle_category)).all()
    return [FineRuleOut.of(rule) for rule in rules]


@router.post(
    "/api/cases/{case_id}/decision", status_code=status.HTTP_201_CREATED, response_model=DecisionOut,
    responses=error_responses(401, 403, 404, 409, 422),
)
def issue(case_id: int, body: DecisionRequest, request: Request, db: Db, user: Authority) -> DecisionOut:
    case = db.get(Case, case_id)
    if case is None:
        raise HTTPException(404, f"No case {case_id}")
    try:
        decision = issue_decision(db, case, user, body.amount, request.app.state.clock())
    except Conflict as error:
        raise HTTPException(409, str(error)) from None
    except Invalid as error:
        raise HTTPException(422, str(error)) from None
    return DecisionOut.of(decision)


@router.get("/api/decisions", response_model=DecisionPage, responses=error_responses(401, 403))
def list_decisions(
    db: Db, user: Authority, page: Annotated[int, Query(ge=1)] = 1, page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> DecisionPage:
    """Newest first."""
    total = db.scalar(select(func.count()).select_from(Decision))
    decisions = db.scalars(
        select(Decision).order_by(Decision.issued_at.desc(), Decision.id.desc()).offset((page - 1) * page_size).limit(page_size)
    ).all()
    return DecisionPage(items=[DecisionSummaryOut.of(d) for d in decisions], total=total, page=page, page_size=page_size)


@router.get("/api/decisions/{decision_id}", response_model=DecisionOut, responses=error_responses(401, 403, 404))
def get_decision(decision_id: int, db: Db, user: Authority) -> DecisionOut:
    decision = db.get(Decision, decision_id)
    if decision is None:
        raise HTTPException(404, f"No decision {decision_id}")
    return DecisionOut.of(decision)

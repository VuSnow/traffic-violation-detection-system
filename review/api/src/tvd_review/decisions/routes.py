"""GET /api/fine-rules, and the decision routes (Task 8)."""

from __future__ import annotations

from fastapi import APIRouter
from sqlalchemy import select

from tvd_review.decisions.models import FineRule
from tvd_review.decisions.schemas import FineRuleOut
from tvd_review.dependencies import Authority, Db
from tvd_review.schemas import error_responses

router = APIRouter(tags=["decisions"])


@router.get("/api/fine-rules", response_model=list[FineRuleOut], responses=error_responses(401, 403))
def list_fine_rules(db: Db, user: Authority) -> list[FineRuleOut]:
    rules = db.scalars(select(FineRule).order_by(FineRule.violation_type, FineRule.vehicle_category)).all()
    return [FineRuleOut.of(rule) for rule in rules]

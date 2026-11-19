"""GET /api/stats: the dashboard's figures (design, Section 7). Days are Vietnam's."""

from __future__ import annotations

import datetime as dt

from fastapi import APIRouter, Request
from pydantic import BaseModel
from sqlalchemy import func, select

from tvd_review.accounts.models import Role
from tvd_review.cameras.models import Camera
from tvd_review.cases.models import STATUSES, Case
from tvd_review.decisions.models import Decision
from tvd_review.dependencies import CurrentUser, Db
from tvd_review.schemas import error_responses
from tvd_review.segments.models import IN_PROGRESS, Segment
from tvd_review.times import VIETNAM, vietnam_day

DAYS = 14

router = APIRouter(tags=["stats"])


class CasesByStatus(BaseModel):
    pending: int
    approved: int
    rejected: int
    decided: int


class CasesByType(BaseModel):
    red_light: int
    wrong_way: int


class CameraCount(BaseModel):
    camera_id: str
    camera_name: str
    count: int


class DayCount(BaseModel):
    date: dt.date  # a day in +07:00
    count: int


class DecisionTotals(BaseModel):
    count: int
    total_amount: int


class StatsOut(BaseModel):
    cases_by_status: CasesByStatus
    cases_by_type: CasesByType
    cases_by_camera: list[CameraCount]
    cases_per_day: list[DayCount]  # the last 14 days, oldest first, days without cases included
    segments_in_progress: int
    decisions: DecisionTotals | None  # null for an officer


@router.get("/api/stats", response_model=StatsOut, responses=error_responses(401))
def stats(request: Request, db: Db, user: CurrentUser) -> StatsOut:
    by_status = dict.fromkeys(STATUSES, 0) | dict(db.execute(select(Case.status, func.count()).group_by(Case.status)).all())
    by_type = {"red_light": 0, "wrong_way": 0} | dict(db.execute(select(Case.violation_type, func.count()).group_by(Case.violation_type)).all())
    count = func.count(Case.id)
    by_camera = db.execute(
        select(Camera.camera_id, Camera.name, count)
        .join(Segment, Segment.camera_id == Camera.camera_id).join(Case, Case.segment_id == Segment.id)
        .group_by(Camera.camera_id, Camera.name).order_by(count.desc(), Camera.camera_id)
    ).all()
    today = request.app.state.clock().astimezone(VIETNAM).date()
    days = [today - dt.timedelta(days=DAYS - 1 - index) for index in range(DAYS)]
    day = vietnam_day(Case.trigger_at)
    per_day = dict(db.execute(select(day, func.count()).where(day >= days[0]).group_by(day)).all())
    in_progress = db.scalar(select(func.count()).select_from(Segment).where(Segment.state.in_(IN_PROGRESS)))
    decisions = None
    if user.role == Role.AUTHORITY:
        issued, total = db.execute(select(func.count(Decision.id), func.coalesce(func.sum(Decision.amount), 0))).one()
        decisions = DecisionTotals(count=issued, total_amount=total)
    return StatsOut(
        cases_by_status=CasesByStatus(**by_status), cases_by_type=CasesByType(**by_type),
        cases_by_camera=[CameraCount(camera_id=camera_id, camera_name=name, count=n) for camera_id, name, n in by_camera],
        cases_per_day=[DayCount(date=d, count=per_day.get(d, 0)) for d in days],
        segments_in_progress=in_progress, decisions=decisions,
    )

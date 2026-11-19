"""Vietnam's time: +07:00 all year (it has no daylight saving), and PostgreSQL's name for it."""

from __future__ import annotations

from datetime import timedelta, timezone

from sqlalchemy import Date, cast, func
from sqlalchemy.sql.elements import ColumnElement

VIETNAM = timezone(timedelta(hours=7), "+07:00")
VIETNAM_ZONE = "Asia/Ho_Chi_Minh"


def vietnam_day(column: ColumnElement) -> ColumnElement:
    """The day in Vietnam of a timestamptz column, in SQL: the day the API's date filters and daily counts mean."""
    return cast(func.timezone(VIETNAM_ZONE, column), Date)

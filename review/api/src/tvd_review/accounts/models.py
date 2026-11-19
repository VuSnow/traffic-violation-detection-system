"""The accounts' tables: who may log in, and the sessions they opened."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column

from tvd_review.db import Base


class Role(StrEnum):
    AUTHORITY = "authority"  # người có thẩm quyền: reviews, corrects plates, issues decisions
    OFFICER = "officer"  # cán bộ cấp dưới: views only


class User(Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint("role IN ('authority', 'officer')", name="role_known"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    full_name: Mapped[str] = mapped_column(String(128))
    title: Mapped[str] = mapped_column(String(128))  # chức vụ, printed on decisions
    unit: Mapped[str] = mapped_column(String(256))  # đơn vị, printed on decisions
    role: Mapped[str] = mapped_column(String(16))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class LoginSession(Base):
    """One login. The browser holds a random token; this table holds only its SHA-256."""

    __tablename__ = "sessions"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("review.users.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

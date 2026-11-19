"""Fine rules and legal bases (configuration, loaded from review/config/fine_rules.yaml), and the decisions issued."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from tvd_review.db import Base


class FineRule(Base):
    __tablename__ = "fine_rules"
    __table_args__ = (
        UniqueConstraint("violation_type", "vehicle_category"),
        CheckConstraint("vehicle_category IN ('car', 'motorcycle')", name="vehicle_category_known"),
        CheckConstraint("min_amount > 0 AND min_amount <= max_amount", name="range_valid"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    violation_type: Mapped[str] = mapped_column(String(16))
    vehicle_category: Mapped[str] = mapped_column(String(16))  # car covers car, bus and truck
    provision: Mapped[str] = mapped_column(String(255))  # Điểm b khoản 9 Điều 6 Nghị định 168/2024/NĐ-CP
    description: Mapped[str] = mapped_column(Text)  # the act, in Vietnamese
    min_amount: Mapped[int] = mapped_column(BigInteger)
    max_amount: Mapped[int] = mapped_column(BigInteger)


class LegalBasis(Base):
    """One "Căn cứ …" line of a decision, in order."""

    __tablename__ = "legal_bases"

    id: Mapped[int] = mapped_column(primary_key=True)
    position: Mapped[int] = mapped_column(Integer, unique=True)
    text: Mapped[str] = mapped_column(Text)


class Decision(Base):
    """A penalty decision. Its JSON columns are copies made when it was issued: later changes to an account or to the
    register never change it, and it is never edited or deleted."""

    __tablename__ = "decisions"
    __table_args__ = (UniqueConstraint("year", "sequence"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    number: Mapped[str] = mapped_column(String(32))  # <sequence>/QĐ-XPHC: it recurs each year, so (year, sequence) is the key
    year: Mapped[int] = mapped_column(Integer)  # in +07:00
    sequence: Mapped[int] = mapped_column(Integer)
    case_id: Mapped[int] = mapped_column(ForeignKey("review.cases.id"), unique=True)
    issuer_id: Mapped[int] = mapped_column(ForeignKey("review.users.id"))
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    issuer: Mapped[dict[str, Any]] = mapped_column(JSONB)
    owner: Mapped[dict[str, Any]] = mapped_column(JSONB)
    vehicle: Mapped[dict[str, Any]] = mapped_column(JSONB)
    violation: Mapped[dict[str, Any]] = mapped_column(JSONB)
    fine_rule_id: Mapped[int] = mapped_column(ForeignKey("review.fine_rules.id"))
    provision: Mapped[str] = mapped_column(String(255))
    amount: Mapped[int] = mapped_column(BigInteger)
    legal_bases: Mapped[list[str]] = mapped_column(JSONB)

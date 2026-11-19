"""The register's tables, in a schema of their own: a real system would ask another authority's register."""

from __future__ import annotations

from datetime import date

from sqlalchemy import CheckConstraint, Date, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from tvd_review.db import Base


class Owner(Base):
    __tablename__ = "owners"
    __table_args__ = {"schema": "registry"}

    id: Mapped[int] = mapped_column(primary_key=True)
    full_name: Mapped[str] = mapped_column(String(128))
    date_of_birth: Mapped[date] = mapped_column(Date)
    id_number: Mapped[str] = mapped_column(String(12), unique=True)  # 12 digits, fictitious
    address: Mapped[str] = mapped_column(String(256))
    phone: Mapped[str] = mapped_column(String(20))
    email: Mapped[str] = mapped_column(String(128))  # on example.com


class Vehicle(Base):
    __tablename__ = "vehicles"
    __table_args__ = (
        CheckConstraint("vehicle_type IN ('car', 'bus', 'truck', 'motorcycle')", name="vehicle_type_known"),
        {"schema": "registry"},
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    plate: Mapped[str] = mapped_column(String(12), unique=True)  # normalised
    plate_display: Mapped[str] = mapped_column(String(20))  # 30A-123.45
    vehicle_type: Mapped[str] = mapped_column(String(16))
    brand: Mapped[str] = mapped_column(String(64))
    model: Mapped[str] = mapped_column(String(64))
    color: Mapped[str] = mapped_column(String(32))
    owner_id: Mapped[int] = mapped_column(ForeignKey("registry.owners.id"), index=True)

    owner: Mapped[Owner] = relationship(lazy="joined")

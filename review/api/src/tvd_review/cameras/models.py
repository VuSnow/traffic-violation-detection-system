"""The cameras of the app: the same ids as the detection service's camera files, with a name and a location."""

from __future__ import annotations

from sqlalchemy import Boolean, String
from sqlalchemy.orm import Mapped, mapped_column

from tvd_review.db import Base


class Camera(Base):
    __tablename__ = "cameras"

    camera_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(128))
    location: Mapped[str] = mapped_column(String(256))  # địa điểm, printed on decisions (fictitious)
    active: Mapped[bool] = mapped_column(Boolean, default=True)

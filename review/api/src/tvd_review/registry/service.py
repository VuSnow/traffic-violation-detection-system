"""Where the owner of a plate is found. The app asks the interface; this version reads the simulated register's
tables, as a real system would ask another authority's register."""

from __future__ import annotations

from abc import ABC, abstractmethod

from sqlalchemy import select
from sqlalchemy.orm import Session

from tvd_review.plates import normalize_plate
from tvd_review.registry.models import Vehicle


class VehicleRegistry(ABC):
    @abstractmethod
    def find(self, plate: str) -> Vehicle | None:
        """The vehicle of a plate typed in any form, with its owner; None when the plate is not registered."""


class SqlVehicleRegistry(VehicleRegistry):
    def __init__(self, db: Session) -> None:
        self.db = db

    def find(self, plate: str) -> Vehicle | None:
        return self.db.scalar(select(Vehicle).where(Vehicle.plate == normalize_plate(plate)))

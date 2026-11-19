"""The register's bodies, as the contract names them. Only the authority ever receives them."""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict


class OwnerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    full_name: str
    date_of_birth: date
    id_number: str
    address: str
    phone: str
    email: str


class VehicleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    plate: str
    plate_display: str
    vehicle_type: Literal["car", "bus", "truck", "motorcycle"]
    brand: str
    model: str
    color: str

"""The register lookup of a reviewed case (design, Section 6.4): its owner and vehicle by the confirmed plate, the
fine rule for its violation and the register's vehicle category, and what the authority should notice."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel
from sqlalchemy.orm import Session

from tvd_review.cases.models import Case
from tvd_review.cases.review import Conflict
from tvd_review.decisions.rules import rule_for
from tvd_review.decisions.schemas import FineRuleOut
from tvd_review.registry.schemas import OwnerOut, VehicleOut
from tvd_review.registry.service import SqlVehicleRegistry, VehicleRegistry


class OwnerLookupOut(BaseModel):
    plate: str  # the confirmed plate searched, normalised
    found: bool
    owner: OwnerOut | None
    vehicle: VehicleOut | None
    fine_rule: FineRuleOut | None
    warnings: list[Literal["vehicle_type_mismatch", "no_fine_rule"]]


def look_up(db: Session, case: Case, registry: VehicleRegistry | None = None) -> OwnerLookupOut:
    if case.status not in ("approved", "decided") or not case.plate:
        raise Conflict("The case has no confirmed plate yet")
    vehicle = (registry or SqlVehicleRegistry(db)).find(case.plate)
    if vehicle is None:
        return OwnerLookupOut(plate=case.plate, found=False, owner=None, vehicle=None, fine_rule=None, warnings=[])
    rule = rule_for(db, case.violation_type, vehicle.vehicle_type)  # the register's type decides the fine
    warnings: list[Literal["vehicle_type_mismatch", "no_fine_rule"]] = []
    if vehicle.vehicle_type != case.vehicle_class:
        warnings.append("vehicle_type_mismatch")
    if rule is None:
        warnings.append("no_fine_rule")
    return OwnerLookupOut(
        plate=case.plate, found=True, owner=OwnerOut.model_validate(vehicle.owner), vehicle=VehicleOut.model_validate(vehicle),
        fine_rule=FineRuleOut.of(rule) if rule else None, warnings=warnings,
    )

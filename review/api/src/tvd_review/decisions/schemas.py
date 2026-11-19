"""The bodies of the fine rules and decisions, as the contract names them."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from tvd_review.decisions.models import FineRule
from tvd_review.decisions.rules import default_amount


class FineRuleOut(BaseModel):
    id: int
    violation_type: Literal["red_light", "wrong_way"]
    vehicle_category: Literal["car", "motorcycle"]
    provision: str
    description: str
    min_amount: int
    max_amount: int
    default_amount: int  # the middle of the range

    @classmethod
    def of(cls, rule: FineRule) -> FineRuleOut:
        return cls(
            id=rule.id, violation_type=rule.violation_type, vehicle_category=rule.vehicle_category, provision=rule.provision,
            description=rule.description, min_amount=rule.min_amount, max_amount=rule.max_amount, default_amount=default_amount(rule),
        )

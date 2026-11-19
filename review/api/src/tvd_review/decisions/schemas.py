"""The bodies of the fine rules and decisions, as the contract names them."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from tvd_review.decisions.models import Decision, FineRule
from tvd_review.decisions.rules import default_amount
from tvd_review.registry.schemas import OwnerOut, VehicleOut
from tvd_review.words import amount_in_words

DEMO_NOTICE = "BẢN DEMO – KHÔNG CÓ GIÁ TRỊ PHÁP LÝ"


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


class DecisionRequest(BaseModel):
    amount: int  # dong, within the fine rule's range


class IssuerOut(BaseModel):
    full_name: str
    title: str
    unit: str


class DecisionViolationOut(BaseModel):
    case_id: int
    event_id: str
    violation_type: Literal["red_light", "wrong_way"]
    description: str  # the act, from the fine rule
    trigger_at: datetime
    camera_id: str
    camera_name: str
    location: str
    plate: str


class DecisionOut(BaseModel):
    """Everything the print page needs, from the copies the decision made when it was issued."""

    id: int
    number: str
    issued_at: datetime
    issuer: IssuerOut
    owner: OwnerOut
    vehicle: VehicleOut
    violation: DecisionViolationOut
    provision: str
    amount: int
    amount_in_words: str
    legal_bases: list[str]
    demo_notice: str

    @classmethod
    def of(cls, decision: Decision) -> DecisionOut:
        return cls(
            id=decision.id, number=decision.number, issued_at=decision.issued_at, issuer=IssuerOut(**decision.issuer),
            owner=OwnerOut(**decision.owner), vehicle=VehicleOut(**decision.vehicle), violation=DecisionViolationOut(**decision.violation),
            provision=decision.provision, amount=decision.amount, amount_in_words=amount_in_words(decision.amount),
            legal_bases=list(decision.legal_bases), demo_notice=DEMO_NOTICE,
        )


class DecisionSummaryOut(BaseModel):
    id: int
    number: str
    issued_at: datetime
    case_id: int
    owner_name: str
    plate: str
    violation_type: Literal["red_light", "wrong_way"]
    amount: int

    @classmethod
    def of(cls, decision: Decision) -> DecisionSummaryOut:
        return cls(
            id=decision.id, number=decision.number, issued_at=decision.issued_at, case_id=decision.case_id,
            owner_name=decision.owner["full_name"], plate=decision.violation["plate"],
            violation_type=decision.violation["violation_type"], amount=decision.amount,
        )


class DecisionPage(BaseModel):
    items: list[DecisionSummaryOut]
    total: int
    page: int
    page_size: int

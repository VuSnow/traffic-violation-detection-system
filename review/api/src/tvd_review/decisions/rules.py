"""The fine rules and the legal bases: configuration (review/config/fine_rules.yaml), loaded into the database."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from tvd_review.decisions.models import FineRule, LegalBasis

CATEGORY = {"car": "car", "bus": "car", "truck": "car", "motorcycle": "motorcycle"}  # a bicycle has no rule


class FineRuleEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    violation_type: Literal["red_light", "wrong_way"]
    vehicle_category: Literal["car", "motorcycle"]
    provision: str = Field(min_length=1, max_length=255)
    description: str = Field(min_length=1)
    min_amount: int = Field(gt=0)
    max_amount: int = Field(gt=0)

    @model_validator(mode="after")
    def range_makes_sense(self) -> FineRuleEntry:
        if self.min_amount > self.max_amount:
            raise ValueError("min_amount is larger than max_amount")
        return self


class FineRulesFile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    legal_bases: list[str] = Field(min_length=1)
    rules: list[FineRuleEntry]


def load_fine_rules(db: Session, file: FineRulesFile) -> list[str]:
    """Rules are added or updated by violation and vehicle category; a rule missing from the file stays, since issued
    decisions name it. The legal bases are replaced, in the file's order. One report line per change."""
    lines = []
    for entry in file.rules:
        rule = db.scalar(
            select(FineRule).where(FineRule.violation_type == entry.violation_type, FineRule.vehicle_category == entry.vehicle_category)
        )
        if rule is None:
            db.add(FineRule(**entry.model_dump()))
            lines.append(f"added {entry.violation_type} {entry.vehicle_category}")
        else:
            for name, value in entry.model_dump().items():
                setattr(rule, name, value)
            lines.append(f"updated {entry.violation_type} {entry.vehicle_category}")
    db.execute(delete(LegalBasis))
    db.add_all(LegalBasis(position=position, text=text) for position, text in enumerate(file.legal_bases, start=1))
    db.commit()
    lines.append(f"legal bases: {len(file.legal_bases)}")
    return lines


def vehicle_category(vehicle_type: str) -> str | None:
    return CATEGORY.get(vehicle_type)


def rule_for(db: Session, violation_type: str, vehicle_type: str) -> FineRule | None:
    """The rule for a violation by a vehicle of the register's type; None for a bicycle, or a rule not configured."""
    category = vehicle_category(vehicle_type)
    if category is None:
        return None
    return db.scalar(select(FineRule).where(FineRule.violation_type == violation_type, FineRule.vehicle_category == category))


def default_amount(rule: FineRule) -> int:
    """The middle of the legal range, rounded down to a thousand dong: the amount the decision form starts with."""
    return (rule.min_amount + rule.max_amount) // 2 // 1000 * 1000


def legal_bases(db: Session) -> list[str]:
    return list(db.scalars(select(LegalBasis.text).order_by(LegalBasis.position)))

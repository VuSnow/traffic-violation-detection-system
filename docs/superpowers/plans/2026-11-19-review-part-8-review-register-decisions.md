# Review App, Part 8: Review, Register and Decisions Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The authority reviews the imported cases and ends them in decisions. Cases are listed and shown in full; the authority approves a case with its plate, rejects it (its evidence is deleted), corrects the plate or withdraws an approval, each act logged; the plate is looked up in a simulated vehicle register, generated reproducibly; the fine rules come from configuration; a decision is issued with its number, its snapshots and the amount in words; the dashboard's figures are counted.

**Architecture:** New packages inside `tvd_review`: `registry` (the `registry` schema, `VehicleRegistry`, the generator, the lookup), `decisions` (fine rules, legal bases, decisions) and `stats`; `cases` gains the review acts (`cases/review.py`) and its routes. Every state change is one conditional `UPDATE … WHERE status IN (…)`, so a second authority acting on the same case gets `409`. Plate rules and the amount in words are the web app's, in Python.

**Tech Stack:** As Part 7, plus Faker (Vietnamese names and addresses for the register).

**Spec:** `docs/superpowers/specs/2026-11-19-review-app-design.md` (Sections 6.3 to 6.5, 7, 8, 9, 11). **Contract:** `review/contract/openapi.yaml`. **The web app's rules this part repeats:** `frontend/src/lib/plates.ts`, `frontend/src/api/fixture/words.ts`.

**Builds on:** Part 7 (`docs/superpowers/plans/2026-11-19-review-part-7-intake-and-processing.md`), merged on `main`: 117 tests.

**Status:** written on 2026-11-19 from the Part 7 code and a probe of Faker 40.54 (`vi_VN`, seeded) on ai_server_2, then executed the same day, task by task on branch `review/part-8`, 204 tests at the end. Every run gave the output written here except in Task 8, which found two faults, fixed here since: the decision's `number` was unique, but it recurs each year, so `test_numbers_start_again_each_year_in_vietnam` failed with `uq_decisions_number` (the key is now `year` and `sequence`, in Task 2's model and migration, and in the design's ERD); and `test_an_officer_never_sees_a_cases_decision` passed before the code existed, since it did not check that the decision was issued (it does now, so the failing run is `9 failed, 1 passed`). Then the web's live run showed a third: an officer's `GET /api/cases/{id}/events` gave the decision's number and amount; Task 8 now hides them (the officer test checks the history too, and `case_events` changed). Task 10 ran on the 4 cases Part 7 imported: 2 test plates, 302 vehicles, `1/QĐ-XPHC` for 19 000 000 đồng with a generated owner, one case rejected and its folder deleted, the figures as written. Installed then: Faker 40.54.0.

## Global Constraints

- Everything from Parts 6 and 7 still holds (Python 3.11, schema `review`, `REVIEW_*` settings, errors as `{"detail": ...}`, every route in the contract, tests on ai_server_2, no `Co-Authored-By`, no real plate in a test or in an expected output).
- The register lives in the PostgreSQL schema `registry`; every other new table in `review`.
- A plate is normalised (upper case, `A–Z` and `0–9` only) and has 5 to 12 characters (design, Section 8.2).
- Case transitions: `pending → approved | rejected`, `approved → approved` (plate corrected), `approved → rejected` (withdrawn), `approved → decided`. A transition applies only from the expected state; otherwise `409`.
- A rejected case keeps its event, reviewer, time and reason; its evidence files are deleted (`docs/event_schema.md`).
- A decision is numbered `<sequence>/QĐ-XPHC`, the sequence counted per year in `+07:00`; it copies the issuer, the owner, the vehicle, the violation, the provision, the amount and the legal bases when it is issued, and is never edited.
- The amount is prefilled at the middle of the legal range and must stay within it (`422` otherwise).
- Owner data appears only in the owner lookup and in decisions, both for the authority only. A case never holds owner data; its `decision` is null for an officer.
- Every decision carries `BẢN DEMO – KHÔNG CÓ GIÁ TRỊ PHÁP LÝ`.
- Fine rules and legal bases are configuration (`review/config/fine_rules.yaml`), starting values to be checked by the team against Decree 168/2024/NĐ-CP before the demo.
- The register's emails are on `example.com`; its people are generated, never real.

## Review Focus

- An officer reading a decided case's history through the API: it says a decision was issued, by whom and when, without its number or amount (Task 8, `test_an_officer_never_sees_a_cases_decision`).
- Two authorities acting on the same case at once: the second gets `409`, and only one act is logged (Task 6, `test_a_second_approval_is_refused`; Task 8, `test_a_case_is_decided_once`).
- A plate typed with spaces, dashes, dots or lower case (`51h-678.90`): it is stored normalised and still matches the OCR's text, so its source is `ocr` (Task 6, `test_the_ocr_plate_typed_another_way_counts_as_the_ocrs`).
- A decision issued just after midnight on 1 January in Vietnam (still 31 December in UTC): it is the first of the new year (Task 8, `test_numbers_start_again_each_year_in_vietnam`).
- The register changed after a decision: the decision keeps what it said (Task 8, `test_a_decision_keeps_what_it_said_when_the_register_changes`).
- A case at 01:00 in Vietnam (18:00 the day before in UTC): it counts, and is filtered, on its Vietnamese day (Task 5, `test_cases_are_filtered_by_their_day_in_vietnam`; Task 9, `test_cases_are_counted_on_their_day_in_vietnam`).

## File Structure

```
review/
  config/fine_rules.yaml               the fine rules and the legal bases (design, Section 6.5)
  local/test_plates.csv                git-ignored: the test videos' real plates, for the register
  api/
    pyproject.toml                     + faker
    migrations/versions/0003_review_register_decisions.py
    src/tvd_review/
      plates.py                        normalize_plate, plate_error, is_vietnamese_plate, format_plate
      words.py                         amount_in_words
      all_models.py                    + registry, decisions
      app.py                           + the decisions and stats routers
      cli.py                           + load-fine-rules, generate-register
      cases/      models.py (+ CaseEvent)  schemas.py (+ CaseOut, EvidenceOut, CasePage, request and event bodies)
                  review.py (Conflict, Invalid, approve, reject, correct_plate)  routes.py (+ the case routes)
      registry/   models.py (Owner, Vehicle)  schemas.py (OwnerOut, VehicleOut, OwnerLookupOut)
                  service.py (VehicleRegistry, SqlVehicleRegistry)  generator.py  lookup.py (look_up)
      decisions/  models.py (FineRule, LegalBasis, Decision)  rules.py  schemas.py  service.py (issue_decision)  routes.py
      stats.py                         GET /api/stats
    tests/
      conftest.py                      + T0, make_case, make_vehicle, fine_rules
      test_plates.py  test_words.py  test_fine_rules.py  test_register.py  test_case_routes.py
      test_review.py  test_owner_lookup.py  test_decisions.py  test_stats.py
      test_tables.py  test_access.py   (extended)
```

---

### Task 0: Branch

- [ ] **Step 1: Start the branch**

```bash
git switch main
git switch -c review/part-8
```

Expected: `Switched to a new branch 'review/part-8'`

---

### Task 1: Plates and amounts in words

**Files:**
- Create: `review/api/src/tvd_review/plates.py`, `review/api/src/tvd_review/words.py`
- Test: `review/api/tests/test_plates.py`, `review/api/tests/test_words.py`

**Interfaces:**
- Produces: `normalize_plate(text) -> str`, `plate_error(text) -> str | None`, `is_vietnamese_plate(text) -> bool`, `format_plate(text) -> str` (the written form, `30A-123.45`); `amount_in_words(amount: int) -> str` ("Mười chín triệu đồng"). The same rules as the web app's `frontend/src/lib/plates.ts` and `frontend/src/api/fixture/words.ts`.

- [ ] **Step 1: Write the failing tests**

`review/api/tests/test_plates.py`:

```python
import pytest

from tvd_review.plates import format_plate, is_vietnamese_plate, normalize_plate, plate_error


def test_a_plate_is_normalised_to_upper_case_letters_and_digits():
    assert normalize_plate(" 30a-123.45 ") == "30A12345"


@pytest.mark.parametrize("text", ["30a-123.45", "AB123", "ABCDEF123456"])
def test_five_to_twelve_letters_or_digits_are_accepted(text):
    assert plate_error(text) is None


@pytest.mark.parametrize("text, error", [(" -. ", "A plate is needed"), ("30-A.1", "A plate has 5 to 12 letters or digits"),
                                         ("30A1234567890", "A plate has 5 to 12 letters or digits")])
def test_other_plates_are_refused_with_the_reason(text, error):
    assert plate_error(text) == error


@pytest.mark.parametrize("text, vietnamese", [("30A12345", True), ("51LD12345", True), ("29B112345", True), ("AB123", False), ("3A12345", False)])
def test_vietnamese_plates_are_recognised(text, vietnamese):
    assert is_vietnamese_plate(text) is vietnamese


@pytest.mark.parametrize("text, written", [("30A12345", "30A-123.45"), ("30A1234", "30A-1234"), ("51LD12345", "51LD-123.45"),
                                           ("29B112345", "29B1-123.45"), ("AB123", "AB123")])
def test_plates_are_written_as_people_write_them(text, written):
    assert format_plate(text) == written
```

`review/api/tests/test_words.py`:

```python
import pytest

from tvd_review.words import amount_in_words


@pytest.mark.parametrize(
    "amount, words",
    [
        (19_000_000, "Mười chín triệu đồng"),
        (4_500_000, "Bốn triệu năm trăm nghìn đồng"),
        (18_250_000, "Mười tám triệu hai trăm năm mươi nghìn đồng"),
        (5_105_000, "Năm triệu một trăm linh năm nghìn đồng"),
        (20_000_000, "Hai mươi triệu đồng"),
        (21_000_000, "Hai mươi mốt triệu đồng"),
        (15_000_000, "Mười lăm triệu đồng"),
    ],
)
def test_an_amount_is_written_in_vietnamese_words(amount, words):
    assert amount_in_words(amount) == words
```

- [ ] **Step 2: Run them to see them fail**

Run: `scripts/server.sh sync && scripts/server.sh review-test tests/test_plates.py tests/test_words.py -q`
Expected: two errors while collecting: `No module named 'tvd_review.plates'` and `No module named 'tvd_review.words'`.

- [ ] **Step 3: Write `review/api/src/tvd_review/plates.py`**

```python
"""Plates are compared normalised: upper case, letters and digits only (design, Section 8.2). The rules are the web
app's (frontend/src/lib/plates.ts), so that the interface refuses what the API refuses."""

from __future__ import annotations

import re

MIN_LENGTH, MAX_LENGTH = 5, 12
# Province (2 digits), series, then 4 or 5 digits. A car's series is 1 or 2 letters (30A, 51LD); a motorcycle's is a
# letter and a digit (29B1). The car form is tried first.
CAR = re.compile(r"^(\d{2})([A-Z]{1,2})(\d{4,5})$")
MOTORCYCLE = re.compile(r"^(\d{2})([A-Z]\d)(\d{4,5})$")


def normalize_plate(text: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", text.upper())


def plate_error(text: str) -> str | None:
    """Why a typed plate cannot be accepted, or None."""
    plate = normalize_plate(text)
    if not plate:
        return "A plate is needed"
    if not MIN_LENGTH <= len(plate) <= MAX_LENGTH:
        return f"A plate has {MIN_LENGTH} to {MAX_LENGTH} letters or digits"
    return None


def is_vietnamese_plate(text: str) -> bool:
    plate = normalize_plate(text)
    return bool(CAR.match(plate) or MOTORCYCLE.match(plate))


def format_plate(text: str) -> str:
    """The written form (30A-123.45), or the plate unchanged when it is not Vietnamese."""
    plate = normalize_plate(text)
    match = CAR.match(plate) or MOTORCYCLE.match(plate)
    if not match:
        return plate
    province, series, number = match.groups()
    digits = f"{number[:3]}.{number[3:]}" if len(number) == 5 else number
    return f"{province}{series}-{digits}"
```

- [ ] **Step 4: Write `review/api/src/tvd_review/words.py`**

```python
"""An amount in Vietnamese words, as a decision writes it (design, Section 6.5)."""

from __future__ import annotations

DIGITS = ["không", "một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín"]
SCALES = ["", "nghìn", "triệu", "tỷ"]


def _group_words(n: int, full: bool) -> list[str]:
    """One group of three digits. ``full`` reads the hundreds even when zero, for a group after a larger one."""
    hundreds, tens, units = n // 100, n // 10 % 10, n % 10
    words: list[str] = []
    if hundreds or full:
        words += [DIGITS[hundreds], "trăm"]
    if tens == 0:
        if units and (hundreds or full):
            words.append("linh")
    elif tens == 1:
        words.append("mười")
    else:
        words += [DIGITS[tens], "mươi"]
    if units == 1 and tens >= 2:
        words.append("mốt")
    elif units == 5 and tens >= 1:
        words.append("lăm")
    elif units:
        words.append(DIGITS[units])
    return words


def amount_in_words(amount: int) -> str:
    groups = []
    while amount > 0:
        groups.append(amount % 1000)
        amount //= 1000
    words: list[str] = []
    for index in range(len(groups) - 1, -1, -1):
        if groups[index]:
            words += _group_words(groups[index], index < len(groups) - 1) + [SCALES[index]]
    text = " ".join(word for word in words if word) or "không"
    text = f"{text} đồng"
    return text[0].upper() + text[1:]
```

- [ ] **Step 5: Run the tests to see them pass**

Run: `scripts/server.sh sync && scripts/server.sh review-test -q`
Expected: `141 passed`

- [ ] **Step 6: Commit**

```bash
git add review/api/src/tvd_review/plates.py review/api/src/tvd_review/words.py review/api/tests/test_plates.py review/api/tests/test_words.py
git commit -m "Normalise plates and write amounts in Vietnamese words, as the web app does"
```

---

### Task 2: The review, register and decision tables

**Files:**
- Modify: `review/api/src/tvd_review/cases/models.py`, `review/api/src/tvd_review/all_models.py`
- Create: `review/api/src/tvd_review/registry/__init__.py`, `registry/models.py`
- Create: `review/api/src/tvd_review/decisions/__init__.py`, `decisions/models.py`
- Create: `review/api/migrations/versions/0003_review_register_decisions.py`
- Test: `review/api/tests/test_tables.py`

**Interfaces:**
- Produces: `CaseEvent(case_id, actor_id, kind, data, at)` with `actor`; `Owner` and `Vehicle` (schema `registry`; `Vehicle.owner`); `FineRule(violation_type, vehicle_category, provision, description, min_amount, max_amount)`, `LegalBasis(position, text)`, `Decision` (the ERD's columns, plus `legal_bases`, the snapshot of the bases it cites).

- [ ] **Step 1: Write the failing tests**

Append to `review/api/tests/test_tables.py`:

```python
from datetime import date

from sqlalchemy import inspect as inspect_tables

from tvd_review.decisions.models import FineRule
from tvd_review.registry.models import Owner, Vehicle


def an_owner(number):
    return Owner(
        full_name="Lê Văn Chủ", date_of_birth=date(1985, 3, 12), id_number=f"00108500{number:04d}",
        address="Số 1 đường Thử, Thành phố Demo", phone="0912 345 678", email=f"chu{number}@example.com",
    )


def test_the_register_lives_in_its_own_schema(engine):
    assert sorted(inspect_tables(engine).get_table_names(schema="registry")) == ["owners", "vehicles"]


def test_a_plate_is_registered_once(db):
    owner = an_owner(1)
    db.add(owner)
    db.flush()
    for _ in range(2):
        db.add(Vehicle(plate="TEST1234", plate_display="TEST1234", vehicle_type="car", brand="Toyota", model="Vios", color="Trắng", owner_id=owner.id))
    with pytest.raises(IntegrityError, match="uq_vehicles_plate"):
        db.commit()


def test_a_fine_range_must_make_sense(db):
    db.add(FineRule(violation_type="red_light", vehicle_category="car", provision="Điều 6", description="d", min_amount=20, max_amount=10))
    with pytest.raises(IntegrityError, match="ck_fine_rules_range_valid"):
        db.commit()
```

- [ ] **Step 2: Run them to see them fail**

Run: `scripts/server.sh sync && scripts/server.sh review-test tests/test_tables.py -q`
Expected: an error while collecting, ending with `ModuleNotFoundError: No module named 'tvd_review.decisions'`

- [ ] **Step 3: Add the audit trail's table**

In `review/api/src/tvd_review/cases/models.py`, the constants after the imports become:

```python
STATUSES = ("pending", "approved", "rejected", "decided")
EVENT_KINDS = ("approved", "rejected", "plate_changed", "decision_issued")
```

and append:

```python
class CaseEvent(Base):
    """One act on a case, for audit (design, Section 6.3): who, when, what, and its data."""

    __tablename__ = "case_events"
    __table_args__ = (CheckConstraint("kind IN ('approved', 'rejected', 'plate_changed', 'decision_issued')", name="kind_known"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("review.cases.id"), index=True)
    actor_id: Mapped[int] = mapped_column(ForeignKey("review.users.id"))
    kind: Mapped[str] = mapped_column(String(16))
    data: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    actor: Mapped[User] = relationship(lazy="joined")
```

- [ ] **Step 4: Write the register's tables**

`review/api/src/tvd_review/registry/__init__.py`:

```python
"""The simulated vehicle register (Part 8): owners and their vehicles, generated, never real."""
```

`review/api/src/tvd_review/registry/models.py`:

```python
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
```

- [ ] **Step 5: Write the decision tables**

`review/api/src/tvd_review/decisions/__init__.py`:

```python
"""Fine rules, legal bases and penalty decisions (Part 8)."""
```

`review/api/src/tvd_review/decisions/models.py`:

```python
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
```

- [ ] **Step 6: List the new modules**

`review/api/src/tvd_review/all_models.py` becomes:

```python
"""Imports every module that defines tables, so that ``Base.metadata`` holds them all, for Alembic and the tests.
Each part that adds tables adds its module here."""

from tvd_review.accounts import models as accounts_models  # noqa: F401
from tvd_review.cameras import models as cameras_models  # noqa: F401
from tvd_review.cases import models as cases_models  # noqa: F401
from tvd_review.decisions import models as decisions_models  # noqa: F401
from tvd_review.registry import models as registry_models  # noqa: F401
from tvd_review.segments import models as segments_models  # noqa: F401
```

- [ ] **Step 7: Write the migration**

`review/api/migrations/versions/0003_review_register_decisions.py`:

```python
"""The audit trail, the register, fine rules, legal bases and decisions (Part 8).

Revision ID: 0003
Revises: 0002
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "case_events",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("case_id", sa.Integer(), nullable=False),
        sa.Column("actor_id", sa.Integer(), nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("data", postgresql.JSONB(), nullable=False),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "kind IN ('approved', 'rejected', 'plate_changed', 'decision_issued')", name=op.f("ck_case_events_kind_known")
        ),
        sa.ForeignKeyConstraint(["case_id"], ["review.cases.id"], name=op.f("fk_case_events_case_id_cases")),
        sa.ForeignKeyConstraint(["actor_id"], ["review.users.id"], name=op.f("fk_case_events_actor_id_users")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_case_events")),
        schema="review",
    )
    op.create_index(op.f("ix_case_events_case_id"), "case_events", ["case_id"], schema="review")
    op.create_table(
        "fine_rules",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("violation_type", sa.String(16), nullable=False),
        sa.Column("vehicle_category", sa.String(16), nullable=False),
        sa.Column("provision", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("min_amount", sa.BigInteger(), nullable=False),
        sa.Column("max_amount", sa.BigInteger(), nullable=False),
        sa.CheckConstraint("vehicle_category IN ('car', 'motorcycle')", name=op.f("ck_fine_rules_vehicle_category_known")),
        sa.CheckConstraint("min_amount > 0 AND min_amount <= max_amount", name=op.f("ck_fine_rules_range_valid")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_fine_rules")),
        sa.UniqueConstraint("violation_type", "vehicle_category", name=op.f("uq_fine_rules_violation_type")),
        schema="review",
    )
    op.create_table(
        "legal_bases",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_legal_bases")),
        sa.UniqueConstraint("position", name=op.f("uq_legal_bases_position")),
        schema="review",
    )
    op.create_table(
        "decisions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("number", sa.String(32), nullable=False),
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("case_id", sa.Integer(), nullable=False),
        sa.Column("issuer_id", sa.Integer(), nullable=False),
        sa.Column("issued_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("issuer", postgresql.JSONB(), nullable=False),
        sa.Column("owner", postgresql.JSONB(), nullable=False),
        sa.Column("vehicle", postgresql.JSONB(), nullable=False),
        sa.Column("violation", postgresql.JSONB(), nullable=False),
        sa.Column("fine_rule_id", sa.Integer(), nullable=False),
        sa.Column("provision", sa.String(255), nullable=False),
        sa.Column("amount", sa.BigInteger(), nullable=False),
        sa.Column("legal_bases", postgresql.JSONB(), nullable=False),
        sa.ForeignKeyConstraint(["case_id"], ["review.cases.id"], name=op.f("fk_decisions_case_id_cases")),
        sa.ForeignKeyConstraint(["issuer_id"], ["review.users.id"], name=op.f("fk_decisions_issuer_id_users")),
        sa.ForeignKeyConstraint(["fine_rule_id"], ["review.fine_rules.id"], name=op.f("fk_decisions_fine_rule_id_fine_rules")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_decisions")),
        sa.UniqueConstraint("case_id", name=op.f("uq_decisions_case_id")),
        sa.UniqueConstraint("year", "sequence", name=op.f("uq_decisions_year")),
        schema="review",
    )
    op.execute("CREATE SCHEMA IF NOT EXISTS registry")
    op.create_table(
        "owners",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("full_name", sa.String(128), nullable=False),
        sa.Column("date_of_birth", sa.Date(), nullable=False),
        sa.Column("id_number", sa.String(12), nullable=False),
        sa.Column("address", sa.String(256), nullable=False),
        sa.Column("phone", sa.String(20), nullable=False),
        sa.Column("email", sa.String(128), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_owners")),
        sa.UniqueConstraint("id_number", name=op.f("uq_owners_id_number")),
        schema="registry",
    )
    op.create_table(
        "vehicles",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("plate", sa.String(12), nullable=False),
        sa.Column("plate_display", sa.String(20), nullable=False),
        sa.Column("vehicle_type", sa.String(16), nullable=False),
        sa.Column("brand", sa.String(64), nullable=False),
        sa.Column("model", sa.String(64), nullable=False),
        sa.Column("color", sa.String(32), nullable=False),
        sa.Column("owner_id", sa.Integer(), nullable=False),
        sa.CheckConstraint(
            "vehicle_type IN ('car', 'bus', 'truck', 'motorcycle')", name=op.f("ck_vehicles_vehicle_type_known")
        ),
        sa.ForeignKeyConstraint(["owner_id"], ["registry.owners.id"], name=op.f("fk_vehicles_owner_id_owners")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_vehicles")),
        sa.UniqueConstraint("plate", name=op.f("uq_vehicles_plate")),
        schema="registry",
    )
    op.create_index(op.f("ix_vehicles_owner_id"), "vehicles", ["owner_id"], schema="registry")


def downgrade() -> None:
    op.drop_index(op.f("ix_vehicles_owner_id"), table_name="vehicles", schema="registry")
    op.drop_table("vehicles", schema="registry")
    op.drop_table("owners", schema="registry")
    op.execute("DROP SCHEMA IF EXISTS registry")
    op.drop_table("decisions", schema="review")
    op.drop_table("legal_bases", schema="review")
    op.drop_table("fine_rules", schema="review")
    op.drop_index(op.f("ix_case_events_case_id"), table_name="case_events", schema="review")
    op.drop_table("case_events", schema="review")
```

- [ ] **Step 8: Run the tests to see them pass**

Run: `scripts/server.sh sync && scripts/server.sh review-test -q`
Expected: `144 passed`. `test_migrations_create_exactly_the_tables_of_the_models` now compares the six new tables too, in both schemas.

- [ ] **Step 9: Commit**

```bash
git add review/api/src/tvd_review/cases/models.py review/api/src/tvd_review/registry review/api/src/tvd_review/decisions \
    review/api/src/tvd_review/all_models.py review/api/migrations/versions/0003_review_register_decisions.py review/api/tests/test_tables.py
git commit -m "Add the tables of the audit trail, the register, fine rules and decisions"
```

---

### Task 3: Fine rules and legal bases

**Files:**
- Create: `review/config/fine_rules.yaml`
- Create: `review/api/src/tvd_review/decisions/rules.py`, `decisions/schemas.py`, `decisions/routes.py`
- Modify: `review/api/src/tvd_review/schemas.py`, `review/api/src/tvd_review/app.py`, `review/api/src/tvd_review/cli.py`
- Modify: `review/api/tests/conftest.py`, `review/api/tests/test_access.py`
- Test: `review/api/tests/test_fine_rules.py`

**Interfaces:**
- Consumes: `FineRule`, `LegalBasis` (Task 2); `read_file`, `with_database` (`cli.py`, Part 7); `Authority`, `Db`.
- Produces: `FineRuleEntry`, `FineRulesFile`, `load_fine_rules(db, file) -> list[str]`, `vehicle_category(vehicle_type) -> str | None`, `rule_for(db, violation_type, vehicle_type) -> FineRule | None`, `default_amount(rule) -> int`, `legal_bases(db) -> list[str]`; `FineRuleOut` with `FineRuleOut.of(rule)`; `error_responses(*codes)` in `tvd_review.schemas`; `GET /api/fine-rules`; the command `load-fine-rules <file>`; the test fixture `fine_rules`, which loads the project's file.

- [ ] **Step 1: Write the configuration, `review/config/fine_rules.yaml`**

```yaml
# The fine rules and the legal bases printed on decisions (design, Section 6.5). Starting values from secondary
# sources on Decree 168/2024/NĐ-CP, in force from 2025-01-01: the team checks them against the official text before
# the demo. Load with: python -m tvd_review.cli load-fine-rules review/config/fine_rules.yaml
legal_bases:
  - "Căn cứ Luật Xử lý vi phạm hành chính ngày 20 tháng 6 năm 2012; Luật sửa đổi, bổ sung một số điều của Luật Xử lý vi phạm hành chính ngày 13 tháng 11 năm 2020;"
  - "Căn cứ Luật Trật tự, an toàn giao thông đường bộ ngày 27 tháng 6 năm 2024;"
  - "Căn cứ Nghị định số 168/2024/NĐ-CP ngày 26 tháng 12 năm 2024 của Chính phủ quy định xử phạt vi phạm hành chính về trật tự, an toàn giao thông trong lĩnh vực giao thông đường bộ;"
rules:
  - violation_type: red_light
    vehicle_category: car
    provision: Điểm b khoản 9 Điều 6 Nghị định 168/2024/NĐ-CP
    description: Không chấp hành hiệu lệnh của đèn tín hiệu giao thông
    min_amount: 18000000
    max_amount: 20000000
  - violation_type: red_light
    vehicle_category: motorcycle
    provision: Điểm c khoản 7 Điều 7 Nghị định 168/2024/NĐ-CP
    description: Không chấp hành hiệu lệnh của đèn tín hiệu giao thông
    min_amount: 4000000
    max_amount: 6000000
  - violation_type: wrong_way
    vehicle_category: car
    provision: Khoản 9 Điều 6 Nghị định 168/2024/NĐ-CP
    description: 'Đi ngược chiều của đường một chiều, đi ngược chiều trên đường có biển "Cấm đi ngược chiều"'
    min_amount: 18000000
    max_amount: 20000000
  - violation_type: wrong_way
    vehicle_category: motorcycle
    provision: Khoản 7 Điều 7 Nghị định 168/2024/NĐ-CP
    description: 'Đi ngược chiều của đường một chiều, đi ngược chiều trên đường có biển "Cấm đi ngược chiều"'
    min_amount: 4000000
    max_amount: 6000000
```

- [ ] **Step 2: Load the project's rules in the tests that need them**

In `review/api/tests/conftest.py`, add after the other imports:

```python
import yaml

from tvd_review.decisions.rules import FineRulesFile, load_fine_rules
```

and append:

```python
FINE_RULES_FILE = API_DIR.parent / "config" / "fine_rules.yaml"


@pytest.fixture
def fine_rules(db: Session) -> None:
    """The project's fine rules and legal bases, loaded."""
    load_fine_rules(db, FineRulesFile.model_validate(yaml.safe_load(FINE_RULES_FILE.read_text(encoding="utf-8"))))
```

- [ ] **Step 3: Write the failing tests**

`review/api/tests/test_fine_rules.py`:

```python
import pytest
from pydantic import ValidationError
from sqlalchemy import select

from conftest import FINE_RULES_FILE
from tvd_review.accounts.models import Role
from tvd_review.cli import main
from tvd_review.decisions.models import FineRule
from tvd_review.decisions.rules import FineRuleEntry, FineRulesFile, default_amount, legal_bases, load_fine_rules, rule_for, vehicle_category


def entry(**fields):
    values = dict(violation_type="red_light", vehicle_category="car", provision="Điều thử", description="Hành vi thử", min_amount=1000, max_amount=3000)
    return FineRuleEntry(**{**values, **fields})


def test_the_projects_rules_and_bases_are_loaded(db, fine_rules):
    assert len(db.scalars(select(FineRule)).all()) == 4
    bases = legal_bases(db)
    assert len(bases) == 3
    assert bases[0].startswith("Căn cứ Luật Xử lý vi phạm hành chính")


def test_loading_again_updates_the_rules_and_replaces_the_bases(db, fine_rules):
    assert load_fine_rules(db, FineRulesFile(legal_bases=["Căn cứ thử;"], rules=[entry()])) == ["updated red_light car", "legal bases: 1"]
    db.expire_all()
    assert rule_for(db, "red_light", "car").provision == "Điều thử"
    assert legal_bases(db) == ["Căn cứ thử;"]


def test_a_range_upside_down_is_refused():
    with pytest.raises(ValidationError, match="min_amount"):
        entry(min_amount=3000, max_amount=1000)


@pytest.mark.parametrize("vehicle, category", [("car", "car"), ("bus", "car"), ("truck", "car"), ("motorcycle", "motorcycle"), ("bicycle", None)])
def test_vehicles_fall_in_the_categories_of_the_rules(vehicle, category):
    assert vehicle_category(vehicle) == category


def test_the_default_amount_is_the_middle_of_the_range(db, fine_rules):
    assert default_amount(rule_for(db, "red_light", "truck")) == 19_000_000
    assert default_amount(rule_for(db, "wrong_way", "motorcycle")) == 5_000_000
    assert rule_for(db, "red_light", "bicycle") is None


def test_the_authority_reads_the_rules(client, make_account, log_in, fine_rules):
    make_account(Role.AUTHORITY, username="truongphong")
    log_in("truongphong")
    rules = client.get("/api/fine-rules").json()
    assert [(rule["violation_type"], rule["vehicle_category"], rule["default_amount"]) for rule in rules] == [
        ("red_light", "car", 19_000_000), ("red_light", "motorcycle", 5_000_000),
        ("wrong_way", "car", 19_000_000), ("wrong_way", "motorcycle", 5_000_000),
    ]


def test_the_load_fine_rules_command_reads_the_projects_file(settings, monkeypatch, capsys):
    monkeypatch.setenv("REVIEW_DATABASE_URL", settings.database_url)
    assert main(["load-fine-rules", str(FINE_RULES_FILE)]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "added red_light car", "added red_light motorcycle", "added wrong_way car", "added wrong_way motorcycle", "legal bases: 3",
    ]
```

- [ ] **Step 4: Run them to see them fail**

Run: `scripts/server.sh sync && scripts/server.sh review-test tests/test_fine_rules.py -q`
Expected: `ImportError while loading conftest`, ending with `ModuleNotFoundError: No module named 'tvd_review.decisions.rules'`

- [ ] **Step 5: Write `review/api/src/tvd_review/decisions/rules.py`**

```python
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
```

- [ ] **Step 6: Write the rule body and the route**

Append to `review/api/src/tvd_review/schemas.py`:

```python
def error_responses(*codes: int) -> dict[int | str, dict[str, object]]:
    """The error answers a route documents, all ErrorMessage."""
    return {code: {"model": ErrorMessage} for code in codes}
```

`review/api/src/tvd_review/decisions/schemas.py`:

```python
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
```

`review/api/src/tvd_review/decisions/routes.py`:

```python
"""GET /api/fine-rules, and the decision routes (Task 8)."""

from __future__ import annotations

from fastapi import APIRouter
from sqlalchemy import select

from tvd_review.decisions.models import FineRule
from tvd_review.decisions.schemas import FineRuleOut
from tvd_review.dependencies import Authority, Db
from tvd_review.schemas import error_responses

router = APIRouter(tags=["decisions"])


@router.get("/api/fine-rules", response_model=list[FineRuleOut], responses=error_responses(401, 403))
def list_fine_rules(db: Db, user: Authority) -> list[FineRuleOut]:
    rules = db.scalars(select(FineRule).order_by(FineRule.violation_type, FineRule.vehicle_category)).all()
    return [FineRuleOut.of(rule) for rule in rules]
```

In `review/api/src/tvd_review/app.py`, add after the other router imports:

```python
from tvd_review.decisions.routes import router as decisions_router
```

and after `app.include_router(cases_router)`:

```python
    app.include_router(decisions_router)
```

- [ ] **Step 7: Add the `load-fine-rules` command**

In `review/api/src/tvd_review/cli.py`, the docstring gains the line

```
    python -m tvd_review.cli load-fine-rules review/config/fine_rules.yaml
```

the imports gain:

```python
from tvd_review.decisions.rules import FineRulesFile, load_fine_rules
```

in `main`, after the `load-cameras` parser:

```python
    fine_rules = commands.add_parser("load-fine-rules", help="load the fine rules and the legal bases of a YAML file")
    fine_rules.add_argument("file", type=Path)
```

and before the `load-cameras` branch, `cameras_file = read_file(args.file, CamerasFile)`:

```python
    if args.command == "load-fine-rules":
        rules_file = read_file(args.file, FineRulesFile)
        if rules_file is None:
            return 2
        return with_database(lambda db: load_fine_rules(db, rules_file))
```

- [ ] **Step 8: Give the route its access rule**

In `review/api/tests/test_access.py`, add to `ACCESS`:

```python
    ("GET", "/api/fine-rules"): "authority",
```

- [ ] **Step 9: Run the tests to see them pass**

Run: `scripts/server.sh sync && scripts/server.sh review-test -q`
Expected: `155 passed`

- [ ] **Step 10: Commit**

```bash
git add review/config/fine_rules.yaml review/api/src/tvd_review/decisions review/api/src/tvd_review/schemas.py review/api/src/tvd_review/app.py \
    review/api/src/tvd_review/cli.py review/api/tests/conftest.py review/api/tests/test_access.py review/api/tests/test_fine_rules.py
git commit -m "Load the fine rules and legal bases from configuration"
```

---

### Task 4: The simulated register

**Files:**
- Modify: `review/api/pyproject.toml`, `review/api/src/tvd_review/cli.py`
- Create: `review/api/src/tvd_review/registry/service.py`, `registry/generator.py`
- Test: `review/api/tests/test_register.py`

**Interfaces:**
- Consumes: `Owner`, `Vehicle` (Task 2); `normalize_plate`, `format_plate`, `plate_error` (Task 1).
- Produces: `VehicleRegistry` (abstract `find(plate) -> Vehicle | None`), `SqlVehicleRegistry(db)`; `RegisterEntry`; `read_test_plates(path) -> list[tuple[str, str]]`; `generate_register(count, seed, test_plates=()) -> list[RegisterEntry]`; `write_register(db, entries) -> int`; the command `generate-register [--count 300] [--seed 2026] [--test-plates review/local/test_plates.csv]`.

- [ ] **Step 1: Add Faker**

In `review/api/pyproject.toml`, add to `dependencies`, after python-multipart:

```toml
    "faker>=30",  # the simulated register's names and addresses (Part 8)
```

Run: `scripts/server.sh sync && scripts/server.sh review "pip install -q -e 'review/api[dev]' && pip list 2>/dev/null | grep -i '^faker '"`
Expected: `Faker 40.<n>.<n>` (40.54.0 on 2026-11-19).

- [ ] **Step 2: Write the failing tests**

`review/api/tests/test_register.py`:

```python
import pytest

from tvd_review.cli import main
from tvd_review.plates import format_plate, is_vietnamese_plate
from tvd_review.registry.generator import generate_register, read_test_plates, write_register
from tvd_review.registry.service import SqlVehicleRegistry


def plates_file(tmp_path, text):
    path = tmp_path / "test_plates.csv"
    path.write_text(text, encoding="utf-8")
    return path


def test_the_same_seed_gives_the_same_register():
    assert generate_register(20, seed=7) == generate_register(20, seed=7)
    assert generate_register(20, seed=7) != generate_register(20, seed=8)


def test_about_seven_vehicles_in_ten_are_motorcycles():
    types = [entry.vehicle_type for entry in generate_register(300, seed=2026)]
    assert 0.6 <= types.count("motorcycle") / len(types) <= 0.8
    assert {"car", "truck", "bus"} <= set(types)


def test_generated_plates_are_vietnamese_and_unique():
    plates = [entry.plate for entry in generate_register(300, seed=2026)]
    assert len(set(plates)) == 300
    assert all(is_vietnamese_plate(plate) for plate in plates)


def test_generated_people_are_fictitious_and_well_formed():
    for entry in generate_register(50, seed=2026):
        assert entry.email.endswith("@example.com")
        assert len(entry.id_number) == 12 and entry.id_number.isdigit()
        assert entry.phone.startswith("09")
        assert entry.full_name and entry.address
        assert 1951 <= entry.date_of_birth.year <= 2006


def test_the_test_plates_come_first(tmp_path):
    test_plates = read_test_plates(plates_file(tmp_path, "plate,vehicle_type\ntest-1234,car\nTEST5678,motorcycle\n"))
    entries = generate_register(5, seed=1, test_plates=test_plates)
    assert [(entry.plate, entry.vehicle_type) for entry in entries[:2]] == [("TEST1234", "car"), ("TEST5678", "motorcycle")]
    assert len(entries) == 7


def test_a_wrong_test_plates_file_is_refused_with_its_line(tmp_path):
    with pytest.raises(ValueError, match="line 3"):
        read_test_plates(plates_file(tmp_path, "plate,vehicle_type\nTEST1234,car\nAB,car\n"))


def test_writing_twice_adds_nothing_and_the_registry_finds_any_written_form(db):
    entries = generate_register(10, seed=3)
    assert write_register(db, entries) == 10
    assert write_register(db, entries) == 0
    vehicle = SqlVehicleRegistry(db).find(format_plate(entries[0].plate).lower())
    assert (vehicle.plate, vehicle.owner.full_name) == (entries[0].plate, entries[0].full_name)
    assert SqlVehicleRegistry(db).find("NOPLATE1") is None


def test_the_generate_register_command_adds_the_test_plates(settings, monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("REVIEW_DATABASE_URL", settings.database_url)
    path = plates_file(tmp_path, "plate,vehicle_type\nTEST1234,car\n")
    assert main(["generate-register", "--count", "5", "--test-plates", str(path)]) == 0
    assert capsys.readouterr().out.strip() == "added 6 vehicles (1 test plates, seed 2026)"
```

- [ ] **Step 3: Run them to see them fail**

Run: `scripts/server.sh sync && scripts/server.sh review-test tests/test_register.py -q`
Expected: `ModuleNotFoundError: No module named 'tvd_review.registry.generator'`

- [ ] **Step 4: Write `review/api/src/tvd_review/registry/service.py`**

```python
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
```

- [ ] **Step 5: Write `review/api/src/tvd_review/registry/generator.py`**

```python
"""The simulated register (design, Section 8.4): owners with Vietnamese names and addresses (Faker, vi_VN),
fictitious ID numbers, mobile numbers and emails on example.com (a domain reserved for examples, so that no real
person is ever addressed), and their vehicles, about 70% motorcycles. A seed makes it the same every time. The test
videos' plates, read from a local file, come first."""

from __future__ import annotations

import csv
import random
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

from faker import Faker
from sqlalchemy import select
from sqlalchemy.orm import Session

from tvd_review.plates import format_plate, normalize_plate, plate_error
from tvd_review.registry.models import Owner, Vehicle

VEHICLE_TYPES = ("car", "bus", "truck", "motorcycle")
PROVINCES = ["29", "30", "31", "36", "43", "47", "49", "51", "59", "60", "61", "65", "72", "92"]
SERIES_LETTERS = "ABCDEFGHKLMNPSTUVXZ"
MODELS = {
    "car": [("Toyota", "Vios"), ("Toyota", "Corolla Cross"), ("Hyundai", "Accent"), ("Kia", "Morning"), ("Mazda", "CX-5"),
            ("Honda", "City"), ("VinFast", "VF 5"), ("Mitsubishi", "Xpander"), ("Ford", "Ranger")],
    "truck": [("Hino", "300 Series"), ("Isuzu", "QKR"), ("Hyundai", "Mighty")],
    "bus": [("Thaco", "Town"), ("Hyundai", "County")],
    "motorcycle": [("Honda", "Wave Alpha"), ("Honda", "Vision"), ("Honda", "Air Blade"), ("Yamaha", "Exciter"),
                   ("Yamaha", "Sirius"), ("Suzuki", "Raider"), ("Piaggio", "Liberty"), ("VinFast", "Feliz S")],
}
COLORS = ["Trắng", "Đen", "Bạc", "Đỏ", "Xanh dương", "Xám", "Vàng", "Nâu"]
OLDEST = date(1951, 1, 1)  # born between 1951 and 2005: from 20 to 75 years old in 2026


@dataclass(frozen=True)
class RegisterEntry:
    full_name: str
    date_of_birth: date
    id_number: str
    address: str
    phone: str
    email: str
    plate: str
    vehicle_type: str
    brand: str
    model: str
    color: str


def ascii_name(name: str) -> str:
    """'Lê Văn Chủ' becomes 'le.van.chu', for an email address."""
    text = unicodedata.normalize("NFKD", name.replace("Đ", "D").replace("đ", "d"))
    return ".".join("".join(c for c in text if not unicodedata.combining(c)).lower().split())


def read_test_plates(path: Path) -> list[tuple[str, str]]:
    """The rows of a CSV with the columns plate and vehicle_type. Its plates are real: the file stays in review/local/."""
    with path.open(encoding="utf-8", newline="") as source:
        rows = list(csv.DictReader(source))
    plates = []
    for line, row in enumerate(rows, start=2):
        plate, vehicle_type = row.get("plate") or "", (row.get("vehicle_type") or "").strip()
        if plate_error(plate) or vehicle_type not in VEHICLE_TYPES:
            raise ValueError(f"{path}, line {line}: a plate of 5 to 12 letters or digits, and a vehicle_type among {', '.join(VEHICLE_TYPES)}")
        plates.append((normalize_plate(plate), vehicle_type))
    return plates


def generate_register(count: int, seed: int, test_plates: Sequence[tuple[str, str]] = ()) -> list[RegisterEntry]:
    """The test plates' vehicles, then ``count`` generated ones, each with its owner. The same seed gives the same
    register, on any day: nothing depends on today's date."""
    fake = Faker("vi_VN")
    fake.seed_instance(seed)
    rng = random.Random(seed)
    used = {plate for plate, _ in test_plates}
    entries = [_entry(fake, rng, plate, vehicle_type) for plate, vehicle_type in test_plates]
    while len(entries) < len(test_plates) + count:
        vehicle_type = "motorcycle" if rng.random() < 0.7 else rng.choices(("car", "truck", "bus"), weights=(8, 1, 1))[0]
        plate = _plate(rng, vehicle_type)
        if plate not in used:
            used.add(plate)
            entries.append(_entry(fake, rng, plate, vehicle_type))
    return entries


def _plate(rng: random.Random, vehicle_type: str) -> str:
    series = rng.choice(SERIES_LETTERS)
    if vehicle_type == "motorcycle":
        series += str(rng.randint(1, 9))
    return f"{rng.choice(PROVINCES)}{series}{rng.randint(0, 99999):05d}"


def _entry(fake: Faker, rng: random.Random, plate: str, vehicle_type: str) -> RegisterEntry:
    name = fake.name()
    born = OLDEST + timedelta(days=rng.randint(0, 55 * 365))
    century_and_sex = (0 if born.year < 2000 else 2) + rng.randint(0, 1)  # the digit after the province, as on ID cards
    brand, model = rng.choice(MODELS[vehicle_type])
    return RegisterEntry(
        full_name=name, date_of_birth=born,
        id_number=f"{rng.randint(1, 96):03d}{century_and_sex}{born.year % 100:02d}{rng.randint(0, 999999):06d}",
        address=fake.address().replace("\n", ", "),
        phone=f"09{rng.randint(0, 99):02d} {rng.randint(0, 999):03d} {rng.randint(0, 999):03d}",
        email=f"{ascii_name(name)}{rng.randint(1, 999)}@example.com",
        plate=plate, vehicle_type=vehicle_type, brand=brand, model=model, color=rng.choice(COLORS),
    )


def write_register(db: Session, entries: Sequence[RegisterEntry]) -> int:
    """Adds the entries whose plate (and owner's ID number) are not registered yet, so a second run adds nothing.
    Returns how many were added."""
    plates = set(db.scalars(select(Vehicle.plate)))
    id_numbers = set(db.scalars(select(Owner.id_number)))
    added = 0
    for entry in entries:
        if entry.plate in plates or entry.id_number in id_numbers:
            continue
        owner = Owner(
            full_name=entry.full_name, date_of_birth=entry.date_of_birth, id_number=entry.id_number,
            address=entry.address, phone=entry.phone, email=entry.email,
        )
        db.add(Vehicle(
            plate=entry.plate, plate_display=format_plate(entry.plate), vehicle_type=entry.vehicle_type,
            brand=entry.brand, model=entry.model, color=entry.color, owner=owner,
        ))
        plates.add(entry.plate)
        id_numbers.add(entry.id_number)
        added += 1
    db.commit()
    return added
```

- [ ] **Step 6: Add the `generate-register` command**

In `review/api/src/tvd_review/cli.py`, the docstring gains the line

```
    python -m tvd_review.cli generate-register [--count 300] [--seed 2026] [--test-plates review/local/test_plates.csv]
```

the imports gain:

```python
from tvd_review.registry.generator import generate_register, read_test_plates, write_register
```

in `main`, after the `load-fine-rules` parser:

```python
    register = commands.add_parser("generate-register", help="fill the simulated register with generated owners and vehicles")
    register.add_argument("--count", type=int, default=300)
    register.add_argument("--seed", type=int, default=2026)
    register.add_argument(
        "--test-plates", type=Path, default=Path("review/local/test_plates.csv"),
        help="the test videos' real plates, a git-ignored CSV with the columns plate and vehicle_type; skipped if absent",
    )
```

and before the `load-fine-rules` branch:

```python
    if args.command == "generate-register":
        try:
            test_plates = read_test_plates(args.test_plates) if args.test_plates.is_file() else []
        except (OSError, ValueError) as error:
            print(f"generate-register: {error}", file=sys.stderr)
            return 2
        entries = generate_register(args.count, args.seed, test_plates)
        return with_database(
            lambda db: [f"added {write_register(db, entries)} vehicles ({len(test_plates)} test plates, seed {args.seed})"]
        )
```

- [ ] **Step 7: Run the tests to see them pass**

Run: `scripts/server.sh sync && scripts/server.sh review-test -q`
Expected: `163 passed`

- [ ] **Step 8: Commit**

```bash
git add review/api/pyproject.toml review/api/src/tvd_review/registry review/api/src/tvd_review/cli.py review/api/tests/test_register.py
git commit -m "Generate the simulated vehicle register, reproducibly, with the test plates first"
```

---

### Task 5: Listing and showing cases

**Files:**
- Create: `review/api/src/tvd_review/times.py`
- Modify: `review/api/src/tvd_review/cases/schemas.py`, `review/api/src/tvd_review/cases/routes.py`
- Modify: `review/api/tests/conftest.py`, `review/api/tests/test_access.py`
- Test: `review/api/tests/test_case_routes.py`

**Interfaces:**
- Consumes: `Case`, `Segment` (Part 7), `Decision` (Task 2), `normalize_plate` (Task 1), `CaseSummary`, `file_url` (Part 7).
- Produces: `VIETNAM` (+07:00), `VIETNAM_ZONE`, `vietnam_day(column)`; `EvidenceFrameOut`, `EvidenceOut.of(case)`, `DecisionRef`, `CaseOut.of(case, decision=None)`, `CasePage`; `found_case(db, case_id) -> Case` (404) and `decision_ref(db, case, user) -> DecisionRef | None` in `cases/routes.py`; `GET /api/cases`, `GET /api/cases/{case_id}`; the test fixtures `T0`, `make_case(**fields)`, `make_vehicle(plate="TEST1234", vehicle_type="car", full_name="Lê Văn Chủ")`, `logged_authority`, `logged_officer`.

- [ ] **Step 1: Give the tests cases, vehicles and logged-in accounts**

In `review/api/tests/conftest.py`, add after the other imports:

```python
from datetime import date

from tvd_review.cases.models import Case
from tvd_review.plates import format_plate
from tvd_review.registry.models import Owner, Vehicle
from tvd_review.segments.models import Segment
```

and append:

```python
T0 = datetime(2026, 11, 19, 7, 0, tzinfo=timezone.utc)  # 14:00 in Vietnam
EVIDENCE_FILES = ("clip.mp4", "before.jpg", "entry.jpg", "after.jpg", "plate.png")


@pytest.fixture
def make_case(db: Session, camera: Camera, settings: Settings) -> Callable[..., Case]:
    """Creates and commits a case of a done segment of cam-a, as the worker leaves it, with its files stored."""
    segment = Segment(camera_id="cam-a", recorded_at=T0, original_filename="a.mp4", submitted_via="device", created_at=T0, state="done")
    db.add(segment)
    db.commit()
    numbers = itertools.count(1)

    def make(**fields) -> Case:
        values = dict(
            segment_id=segment.id, event_id=f"evt-test-{next(numbers)}", violation_type="red_light", vehicle_class="car",
            trigger_at=T0, why="Crossed the stop line while the signal was red", ocr_status="read", ocr_text="TEST1234",
            ocr_agreement=0.9, record={},
            evidence={
                "clip": "clip.mp4", "plate": "plate.png",
                "frames": [{"role": "before", "file": "before.jpg"}, {"role": "entry", "file": "entry.jpg"}, {"role": "after", "file": "after.jpg"}],
            },
        )
        case = Case(**{**values, **fields})
        db.add(case)
        db.commit()
        folder = settings.storage_dir / f"cases/{case.id}"
        folder.mkdir(parents=True, exist_ok=True)
        for name in EVIDENCE_FILES:
            (folder / name).write_bytes(name.encode())
        return case

    return make


@pytest.fixture
def make_vehicle(db: Session) -> Callable[..., Vehicle]:
    """Registers a vehicle and its owner (fictitious, as the register's people are)."""
    numbers = itertools.count(1)

    def make(plate: str = "TEST1234", vehicle_type: str = "car", full_name: str = "Lê Văn Chủ") -> Vehicle:
        number = next(numbers)
        owner = Owner(
            full_name=full_name, date_of_birth=date(1985, 3, 12), id_number=f"001085{number:06d}",
            address="Số 1 đường Thử, phường Trung Tâm, Thành phố Demo", phone="0912 345 678", email=f"chu{number}@example.com",
        )
        vehicle = Vehicle(
            plate=plate, plate_display=format_plate(plate), vehicle_type=vehicle_type, brand="Toyota", model="Vios", color="Trắng", owner=owner,
        )
        db.add(vehicle)
        db.commit()
        return vehicle

    return make


@pytest.fixture
def logged_authority(make_account: Callable[..., User], log_in: Callable[..., None]) -> User:
    user = make_account(Role.AUTHORITY, username="truongphong")
    log_in("truongphong")
    return user


@pytest.fixture
def logged_officer(make_account: Callable[..., User], log_in: Callable[..., None]) -> User:
    user = make_account(Role.OFFICER, username="canbo")
    log_in("canbo")
    return user
```

- [ ] **Step 2: Write the failing tests**

`review/api/tests/test_case_routes.py`:

```python
from datetime import datetime, timezone

from conftest import T0
from tvd_review.cameras.models import Camera
from tvd_review.segments.models import Segment


def at(hour, day=19):
    return datetime(2026, 11, day, hour, 0, tzinfo=timezone.utc)


def ids(response):
    return [case["id"] for case in response.json()["items"]]


def test_cases_are_listed_newest_first(client, logged_officer, make_case):
    old, new = make_case(trigger_at=at(7)), make_case(trigger_at=at(8))
    response = client.get("/api/cases")
    assert ids(response) == [new.id, old.id]
    assert response.json()["total"] == 2


def test_cases_are_filtered_by_status_and_violation(client, logged_officer, make_case):
    make_case()
    rejected = make_case(status="rejected")
    wrong_way = make_case(violation_type="wrong_way")
    assert ids(client.get("/api/cases", params={"status": "rejected"})) == [rejected.id]
    assert ids(client.get("/api/cases", params={"violation_type": "wrong_way"})) == [wrong_way.id]


def test_cases_are_filtered_by_camera(client, logged_officer, make_case, db):
    make_case()
    db.add(Camera(camera_id="cam-b", name="Camera B", location="Ngã tư B", active=True))
    segment = Segment(camera_id="cam-b", recorded_at=T0, original_filename="b.mp4", submitted_via="device", created_at=T0, state="done")
    db.add(segment)
    db.commit()
    other = make_case(segment_id=segment.id)
    assert ids(client.get("/api/cases", params={"camera_id": "cam-b"})) == [other.id]


def test_cases_are_filtered_by_their_day_in_vietnam(client, logged_officer, make_case):
    late = make_case(trigger_at=at(18))  # 01:00 on the 20th in Vietnam
    make_case(trigger_at=at(10))
    assert ids(client.get("/api/cases", params={"date_from": "2026-11-20", "date_to": "2026-11-20"})) == [late.id]


def test_cases_are_found_by_part_of_a_plate_typed_any_way(client, logged_officer, make_case):
    read = make_case(ocr_text="TEST1234")
    confirmed = make_case(ocr_status="unreadable", ocr_text=None, status="approved", plate="ABCD5678")
    assert ids(client.get("/api/cases", params={"q": "st-12"})) == [read.id]
    assert ids(client.get("/api/cases", params={"q": "cd 56"})) == [confirmed.id]


def test_cases_are_paged(client, logged_officer, make_case):
    for _ in range(3):
        make_case()
    body = client.get("/api/cases", params={"page": 2, "page_size": 2}).json()
    assert (body["total"], len(body["items"]), body["page"], body["page_size"]) == (3, 1, 2, 2)


def test_a_case_shows_its_evidence_and_its_review(client, logged_officer, make_case):
    case = make_case(needs_attention=["plate_uncertain"], signal_source="camera")
    body = client.get(f"/api/cases/{case.id}").json()
    files = f"/api/cases/{case.id}/files"
    assert body["evidence"] == {
        "deleted": False, "clip_url": f"{files}/clip.mp4", "plate_url": f"{files}/plate.png",
        "frames": [{"role": "before", "url": f"{files}/before.jpg"}, {"role": "entry", "url": f"{files}/entry.jpg"}, {"role": "after", "url": f"{files}/after.jpg"}],
    }
    assert (body["event_id"], body["signal_source"], body["needs_attention"], body["reviewer"], body["decision"]) == (
        case.event_id, "camera", ["plate_uncertain"], None, None,
    )
    assert "owner" not in body


def test_a_rejected_case_shows_its_evidence_deleted(client, logged_officer, make_case):
    case = make_case(status="rejected", reject_reason="Không vi phạm", evidence={"deleted": True})
    body = client.get(f"/api/cases/{case.id}").json()
    assert body["evidence"] == {"deleted": True, "clip_url": None, "frames": [], "plate_url": None}
    assert (body["thumbnail_url"], body["reject_reason"]) == (None, "Không vi phạm")


def test_an_unknown_case_is_not_found(client, logged_officer):
    assert client.get("/api/cases/99").status_code == 404
```

- [ ] **Step 3: Run them to see them fail**

Run: `scripts/server.sh sync && scripts/server.sh review-test tests/test_case_routes.py -q`
Expected: `8 failed, 1 passed`: the routes do not exist yet; `test_an_unknown_case_is_not_found` passes already, since no route answers.

- [ ] **Step 4: Write `review/api/src/tvd_review/times.py`**

```python
"""Vietnam's time: +07:00 all year (it has no daylight saving), and PostgreSQL's name for it."""

from __future__ import annotations

from datetime import timedelta, timezone

from sqlalchemy import Date, cast, func
from sqlalchemy.sql.elements import ColumnElement

VIETNAM = timezone(timedelta(hours=7), "+07:00")
VIETNAM_ZONE = "Asia/Ho_Chi_Minh"


def vietnam_day(column: ColumnElement) -> ColumnElement:
    """The day in Vietnam of a timestamptz column, in SQL: the day the API's date filters and daily counts mean."""
    return cast(func.timezone(VIETNAM_ZONE, column), Date)
```

- [ ] **Step 5: Add the case bodies**

In `review/api/src/tvd_review/cases/schemas.py`, add after the other imports:

```python
from tvd_review.accounts.schemas import AccountRef
```

and append:

```python
class EvidenceFrameOut(BaseModel):
    role: Literal["before", "entry", "after", "estimated_entry", "first_seen"]
    url: str


class EvidenceOut(BaseModel):
    deleted: bool  # true once the case was rejected and its files deleted
    clip_url: str | None
    frames: list[EvidenceFrameOut]
    plate_url: str | None

    @classmethod
    def of(cls, case: Case) -> EvidenceOut:
        evidence = case.evidence
        if evidence.get("deleted"):
            return cls(deleted=True, clip_url=None, frames=[], plate_url=None)
        return cls(
            deleted=False,
            clip_url=file_url(case.id, evidence["clip"]) if evidence.get("clip") else None,
            frames=[EvidenceFrameOut(role=frame["role"], url=file_url(case.id, frame["file"])) for frame in evidence.get("frames", [])],
            plate_url=file_url(case.id, evidence["plate"]) if evidence.get("plate") else None,
        )


class DecisionRef(BaseModel):
    id: int
    number: str


class CaseOut(CaseSummary):
    """A whole case. It never holds owner data; its decision is null for an officer."""

    event_id: str
    start_at: datetime | None
    end_at: datetime | None
    why: str
    signal_source: Literal["camera", "simulated_overlay"] | None
    ocr_agreement: float | None
    plate_source: Literal["ocr", "reviewer"] | None
    notes: str | None
    reject_reason: str | None
    reviewer: AccountRef | None
    reviewed_at: datetime | None
    evidence: EvidenceOut
    decision: DecisionRef | None

    @classmethod
    def of(cls, case: Case, decision: DecisionRef | None = None) -> CaseOut:  # type: ignore[override]
        return cls(
            **CaseSummary.of(case).model_dump(), event_id=case.event_id, start_at=case.start_at, end_at=case.end_at,
            why=case.why, signal_source=case.signal_source, ocr_agreement=case.ocr_agreement, plate_source=case.plate_source,
            notes=case.notes, reject_reason=case.reject_reason,
            reviewer=AccountRef.model_validate(case.reviewer) if case.reviewer else None, reviewed_at=case.reviewed_at,
            evidence=EvidenceOut.of(case), decision=decision,
        )


class CasePage(BaseModel):
    items: list[CaseSummary]
    total: int
    page: int
    page_size: int
```

- [ ] **Step 6: Add the routes**

In `review/api/src/tvd_review/cases/routes.py`, the imports become:

```python
from __future__ import annotations

from datetime import date
from typing import Annotated, Any, Literal

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import FileResponse
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from tvd_review.accounts.models import Role, User
from tvd_review.cases.models import Case
from tvd_review.cases.schemas import CaseOut, CasePage, CaseStatus, CaseSummary, DecisionRef, ViolationType
from tvd_review.decisions.models import Decision
from tvd_review.dependencies import CurrentUser, Db
from tvd_review.plates import normalize_plate
from tvd_review.schemas import ErrorMessage, error_responses
from tvd_review.segments.models import Segment
from tvd_review.times import vietnam_day
```

and append:

```python
def found_case(db: Session, case_id: int) -> Case:
    case = db.get(Case, case_id)
    if case is None:
        raise HTTPException(404, f"No case {case_id}")
    return case


def decision_ref(db: Session, case: Case, user: User) -> DecisionRef | None:
    """A case's decision, for the authority only: for an officer it is always null (contract)."""
    if user.role != Role.AUTHORITY:
        return None
    decision = db.scalar(select(Decision).where(Decision.case_id == case.id))
    return DecisionRef(id=decision.id, number=decision.number) if decision else None


@router.get("/api/cases", response_model=CasePage, responses=error_responses(401))
def list_cases(
    db: Db, user: CurrentUser, status: CaseStatus | None = None, violation_type: ViolationType | None = None,
    camera_id: str | None = None, date_from: date | None = None, date_to: date | None = None, q: str | None = None,
    page: Annotated[int, Query(ge=1)] = 1, page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> CasePage:
    """Newest trigger first. Days are Vietnam's; ``q`` is part of a plate, confirmed or read, compared normalised."""
    query = select(Case)
    if status:
        query = query.where(Case.status == status)
    if violation_type:
        query = query.where(Case.violation_type == violation_type)
    if camera_id:
        query = query.where(Case.segment.has(Segment.camera_id == camera_id))
    if date_from:
        query = query.where(vietnam_day(Case.trigger_at) >= date_from)
    if date_to:
        query = query.where(vietnam_day(Case.trigger_at) <= date_to)
    text = normalize_plate(q or "")
    if text:
        read = func.regexp_replace(func.upper(func.coalesce(Case.ocr_text, "")), "[^A-Z0-9]", "", "g")
        query = query.where(or_(Case.plate.contains(text), read.contains(text)))
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    cases = db.scalars(query.order_by(Case.trigger_at.desc(), Case.id.desc()).offset((page - 1) * page_size).limit(page_size)).all()
    return CasePage(items=[CaseSummary.of(case) for case in cases], total=total, page=page, page_size=page_size)


@router.get("/api/cases/{case_id}", response_model=CaseOut, responses=error_responses(401, 404))
def get_case(case_id: int, db: Db, user: CurrentUser) -> CaseOut:
    case = found_case(db, case_id)
    return CaseOut.of(case, decision_ref(db, case, user))
```

- [ ] **Step 7: Give the routes their access rules**

In `review/api/tests/test_access.py`, add to `ACCESS`:

```python
    ("GET", "/api/cases"): "logged_in",
    ("GET", "/api/cases/{case_id}"): "logged_in",
```

- [ ] **Step 8: Run the tests to see them pass**

Run: `scripts/server.sh sync && scripts/server.sh review-test -q`
Expected: `172 passed`

- [ ] **Step 9: Commit**

```bash
git add review/api/src/tvd_review/times.py review/api/src/tvd_review/cases review/api/tests/conftest.py \
    review/api/tests/test_access.py review/api/tests/test_case_routes.py
git commit -m "List the cases with their filters, and show a case with its evidence"
```

---

### Task 6: Reviewing a case

**Files:**
- Create: `review/api/src/tvd_review/cases/review.py`
- Modify: `review/api/src/tvd_review/cases/schemas.py`, `review/api/src/tvd_review/cases/routes.py`, `review/api/tests/test_access.py`
- Test: `review/api/tests/test_review.py`

**Interfaces:**
- Consumes: `Case`, `CaseEvent` (Task 2), `normalize_plate`, `plate_error` (Task 1), `Storage` (Part 7), `found_case`, `CaseOut` (Task 5).
- Produces: `Conflict` (409) and `Invalid` (422); `transition(db, case_id, allowed, values) -> bool`; `approve(db, case, user, plate, notes, now) -> Case`, `reject(db, case, user, reason, now, storage) -> Case`, `correct_plate(db, case, user, plate, now) -> Case`; `ApproveRequest`, `RejectRequest`, `PlateRequest`, `CaseEventOut`; `POST /api/cases/{case_id}/approve`, `POST /api/cases/{case_id}/reject`, `PUT /api/cases/{case_id}/plate`, `GET /api/cases/{case_id}/events`.

- [ ] **Step 1: Write the failing tests**

`review/api/tests/test_review.py`:

```python
from datetime import datetime

from tvd_review.accounts.models import Role


def approve(client, case, plate="TEST1234", notes=None):
    return client.post(f"/api/cases/{case.id}/approve", json={"plate": plate, "notes": notes})


def reject(client, case, reason="Xe dừng đúng vạch"):
    return client.post(f"/api/cases/{case.id}/reject", json={"reason": reason})


def kinds(client, case):
    return [event["kind"] for event in client.get(f"/api/cases/{case.id}/events").json()]


def test_the_ocr_plate_typed_another_way_counts_as_the_ocrs(client, logged_authority, make_case, clock):
    case = make_case(ocr_text="TEST1234")
    body = approve(client, case, plate="test-12.34", notes="  Rõ biển  ").json()
    assert (body["status"], body["plate"], body["plate_source"], body["notes"]) == ("approved", "TEST1234", "ocr", "Rõ biển")
    assert body["reviewer"]["full_name"] == "Nguyễn Văn Thử"
    assert datetime.fromisoformat(body["reviewed_at"]) == clock.now


def test_a_plate_read_otherwise_is_the_reviewers(client, logged_authority, make_case):
    assert approve(client, make_case(), plate="TEST9999").json()["plate_source"] == "reviewer"


def test_an_uncertain_reading_is_never_the_ocrs(client, logged_authority, make_case):
    case = make_case(ocr_status="uncertain", ocr_text="TEST1234")
    assert approve(client, case, plate="TEST1234").json()["plate_source"] == "reviewer"


def test_a_second_approval_is_refused(client, logged_authority, make_case):
    case = make_case()
    assert approve(client, case).status_code == 200
    assert approve(client, case).status_code == 409
    assert kinds(client, case) == ["approved"]


def test_a_plate_too_short_is_refused_and_the_case_stays_pending(client, logged_authority, make_case):
    case = make_case()
    response = approve(client, case, plate="AB1")
    assert response.status_code == 422
    assert "5 to 12" in response.json()["detail"]
    assert client.get(f"/api/cases/{case.id}").json()["status"] == "pending"


def test_a_bicycle_can_only_be_rejected(client, logged_authority, make_case):
    case = make_case(vehicle_class="bicycle", ocr_status="no_plate_found", ocr_text=None)
    response = approve(client, case)
    assert response.status_code == 422
    assert "bicycle" in response.json()["detail"]


def test_a_rejection_needs_a_reason(client, logged_authority, make_case):
    assert reject(client, make_case(), reason="   ").status_code == 422


def test_a_rejection_deletes_the_evidence(client, logged_authority, make_case, settings):
    case = make_case()
    body = reject(client, case).json()
    assert (body["status"], body["reject_reason"], body["evidence"]["deleted"], body["thumbnail_url"]) == (
        "rejected", "Xe dừng đúng vạch", True, None,
    )
    assert not (settings.storage_dir / f"cases/{case.id}").exists()
    assert client.get(f"/api/cases/{case.id}/files/clip.mp4").status_code == 404


def test_an_approval_is_withdrawn_with_a_reason(client, logged_authority, make_case):
    case = make_case()
    approve(client, case)
    assert reject(client, case, reason="Xác nhận nhầm").json()["status"] == "rejected"
    events = client.get(f"/api/cases/{case.id}/events").json()
    assert [event["kind"] for event in events] == ["approved", "rejected"]
    assert events[1]["data"] == {"reason": "Xác nhận nhầm", "from_status": "approved"}


def test_a_decided_case_cannot_be_rejected(client, logged_authority, make_case):
    assert reject(client, make_case(status="decided", plate="TEST1234")).status_code == 409


def test_the_plate_is_corrected_only_while_approved(client, logged_authority, make_case):
    case = make_case()
    assert client.put(f"/api/cases/{case.id}/plate", json={"plate": "TEST5678"}).status_code == 409
    approve(client, case)
    body = client.put(f"/api/cases/{case.id}/plate", json={"plate": "test 5678"}).json()
    assert (body["plate"], body["plate_source"]) == ("TEST5678", "reviewer")
    assert client.get(f"/api/cases/{case.id}/events").json()[-1]["data"] == {"before": "TEST1234", "after": "TEST5678"}


def test_the_audit_trail_is_shown_to_an_officer_oldest_first(client, make_account, log_in, make_case, clock):
    case = make_case()
    make_account(Role.AUTHORITY, username="truongphong")
    log_in("truongphong")
    approve(client, case)
    clock.advance(minutes=5)
    client.put(f"/api/cases/{case.id}/plate", json={"plate": "TEST5678"})
    make_account(username="canbo")
    log_in("canbo")
    events = client.get(f"/api/cases/{case.id}/events").json()
    assert [(event["kind"], event["actor"]["full_name"]) for event in events] == [
        ("approved", "Nguyễn Văn Thử"), ("plate_changed", "Nguyễn Văn Thử"),
    ]
```

- [ ] **Step 2: Run them to see them fail**

Run: `scripts/server.sh sync && scripts/server.sh review-test tests/test_review.py -q`
Expected: `12 failed`: the routes do not exist yet.

- [ ] **Step 3: Write `review/api/src/tvd_review/cases/review.py`**

```python
"""The review acts on a case (design, Section 6.3). Each changes the case only from the state it expects, in one
UPDATE, so that a second authority acting on the same case gets Conflict; each is logged in case_events."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Any

from sqlalchemy import update
from sqlalchemy.orm import Session

from tvd_review.accounts.models import User
from tvd_review.cases.models import Case, CaseEvent
from tvd_review.plates import normalize_plate, plate_error
from tvd_review.storage import Storage


class Conflict(Exception):
    """Not allowed in the case's current state (409)."""


class Invalid(Exception):
    """A value the review cannot accept (422)."""


def transition(db: Session, case_id: int, allowed: Sequence[str], values: dict[str, Any]) -> bool:
    """Applies ``values`` if the case is still in one of the ``allowed`` statuses; False if another act came first."""
    result = db.execute(update(Case).where(Case.id == case_id, Case.status.in_(allowed)).values(**values))
    return result.rowcount == 1


def log(db: Session, case: Case, user: User, kind: str, data: dict[str, Any], at: datetime) -> None:
    db.add(CaseEvent(case_id=case.id, actor_id=user.id, kind=kind, data=data, at=at))


def checked_plate(text: str) -> str:
    error = plate_error(text)
    if error:
        raise Invalid(error)
    return normalize_plate(text)


def plate_source(case: Case, plate: str) -> str:
    """ocr when the confirmed plate is a text the OCR was sure of; reviewer otherwise (docs/event_schema.md)."""
    return "ocr" if case.ocr_status == "read" and normalize_plate(case.ocr_text or "") == plate else "reviewer"


def approve(db: Session, case: Case, user: User, plate_text: str, notes: str | None, now: datetime) -> Case:
    if case.vehicle_class == "bicycle":
        raise Invalid("A bicycle has no plate: the case can only be rejected")
    plate = checked_plate(plate_text)
    notes = (notes or "").strip() or None
    source = plate_source(case, plate)
    values = {"status": "approved", "plate": plate, "plate_source": source, "notes": notes, "reviewer_id": user.id, "reviewed_at": now}
    if not transition(db, case.id, ("pending",), values):
        raise Conflict("The case is not pending")
    log(db, case, user, "approved", {"plate": plate, "plate_source": source, "notes": notes}, now)
    db.commit()
    db.refresh(case)
    return case


def reject(db: Session, case: Case, user: User, reason: str, now: datetime, storage: Storage) -> Case:
    """Rejects a pending case, or withdraws an approved one. The vehicle is cleared: its evidence files are deleted,
    and the case keeps its event, reviewer, time and reason."""
    reason = reason.strip()
    if not reason:
        raise Invalid("A reason is needed")
    from_status = case.status
    values = {"status": "rejected", "reject_reason": reason, "reviewer_id": user.id, "reviewed_at": now, "evidence": {"deleted": True}}
    if not transition(db, case.id, ("pending", "approved"), values):
        raise Conflict("The case is already rejected or decided")
    log(db, case, user, "rejected", {"reason": reason, "from_status": from_status}, now)
    db.commit()
    storage.delete_folder(f"cases/{case.id}")
    db.refresh(case)
    return case


def correct_plate(db: Session, case: Case, user: User, plate_text: str, now: datetime) -> Case:
    plate = checked_plate(plate_text)
    before = case.plate
    if not transition(db, case.id, ("approved",), {"plate": plate, "plate_source": plate_source(case, plate)}):
        raise Conflict("The plate can be corrected only while the case is approved")
    log(db, case, user, "plate_changed", {"before": before, "after": plate}, now)
    db.commit()
    db.refresh(case)
    return case
```

- [ ] **Step 4: Add the request and event bodies**

In `review/api/src/tvd_review/cases/schemas.py`, the line `from typing import Literal` becomes `from typing import Any, Literal`, `from pydantic import BaseModel` becomes `from pydantic import BaseModel, Field`, `from tvd_review.cases.models import Case` becomes `from tvd_review.cases.models import Case, CaseEvent`, and append:

```python
class ApproveRequest(BaseModel):
    plate: str = Field(min_length=1, max_length=20)  # as typed: normalised by the API, 5 to 12 characters
    notes: str | None = Field(default=None, max_length=1000)


class RejectRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=1000)


class PlateRequest(BaseModel):
    plate: str = Field(min_length=1, max_length=20)


class CaseEventOut(BaseModel):
    id: int
    kind: Literal["approved", "rejected", "plate_changed", "decision_issued"]
    actor: AccountRef
    data: dict[str, Any]
    at: datetime

    @classmethod
    def of(cls, event: CaseEvent) -> CaseEventOut:
        return cls(id=event.id, kind=event.kind, actor=AccountRef.model_validate(event.actor), data=event.data, at=event.at)
```

- [ ] **Step 5: Add the routes**

In `review/api/src/tvd_review/cases/routes.py`, add to the imports:

```python
from collections.abc import Callable

from tvd_review.cases.models import CaseEvent
from tvd_review.cases.review import Conflict, Invalid, approve, correct_plate, reject
from tvd_review.cases.schemas import ApproveRequest, CaseEventOut, PlateRequest, RejectRequest
from tvd_review.dependencies import Authority
```

and append:

```python
def acting(act: Callable[[], Case]) -> Case:
    """Runs a review act, its refusals answered as 409 and 422."""
    try:
        return act()
    except Conflict as error:
        raise HTTPException(409, str(error)) from None
    except Invalid as error:
        raise HTTPException(422, str(error)) from None


ACT_ERRORS = error_responses(401, 403, 404, 409, 422)


@router.post("/api/cases/{case_id}/approve", response_model=CaseOut, responses=ACT_ERRORS)
def approve_case(case_id: int, body: ApproveRequest, request: Request, db: Db, user: Authority) -> CaseOut:
    case = found_case(db, case_id)
    return CaseOut.of(acting(lambda: approve(db, case, user, body.plate, body.notes, request.app.state.clock())))


@router.post("/api/cases/{case_id}/reject", response_model=CaseOut, responses=ACT_ERRORS)
def reject_case(case_id: int, body: RejectRequest, request: Request, db: Db, user: Authority) -> CaseOut:
    """Rejects a pending case, or withdraws an approved one; the evidence files are deleted."""
    state = request.app.state
    case = found_case(db, case_id)
    return CaseOut.of(acting(lambda: reject(db, case, user, body.reason, state.clock(), state.storage)))


@router.put("/api/cases/{case_id}/plate", response_model=CaseOut, responses=ACT_ERRORS)
def correct_case_plate(case_id: int, body: PlateRequest, request: Request, db: Db, user: Authority) -> CaseOut:
    case = found_case(db, case_id)
    return CaseOut.of(acting(lambda: correct_plate(db, case, user, body.plate, request.app.state.clock())))


@router.get("/api/cases/{case_id}/events", response_model=list[CaseEventOut], responses=error_responses(401, 404))
def case_events(case_id: int, db: Db, user: CurrentUser) -> list[CaseEventOut]:
    """The case's audit trail, oldest first."""
    found_case(db, case_id)
    events = db.scalars(select(CaseEvent).where(CaseEvent.case_id == case_id).order_by(CaseEvent.at, CaseEvent.id)).all()
    return [CaseEventOut.of(event) for event in events]
```

- [ ] **Step 6: Give the routes their access rules**

In `review/api/tests/test_access.py`, add to `ACCESS`:

```python
    ("POST", "/api/cases/{case_id}/approve"): "authority",
    ("POST", "/api/cases/{case_id}/reject"): "authority",
    ("PUT", "/api/cases/{case_id}/plate"): "authority",
    ("GET", "/api/cases/{case_id}/events"): "logged_in",
```

- [ ] **Step 7: Run the tests to see them pass**

Run: `scripts/server.sh sync && scripts/server.sh review-test -q`
Expected: `184 passed`

- [ ] **Step 8: Commit**

```bash
git add review/api/src/tvd_review/cases review/api/tests/test_access.py review/api/tests/test_review.py
git commit -m "Approve, reject, withdraw and correct cases, each act logged"
```

---

### Task 7: Looking the owner up

**Files:**
- Create: `review/api/src/tvd_review/registry/schemas.py`, `registry/lookup.py`
- Modify: `review/api/src/tvd_review/cases/routes.py`, `review/api/tests/test_access.py`
- Test: `review/api/tests/test_owner_lookup.py`

**Interfaces:**
- Consumes: `SqlVehicleRegistry` (Task 4), `rule_for`, `FineRuleOut` (Task 3), `Conflict` (Task 6), `found_case` (Task 5).
- Produces: `OwnerOut`, `VehicleOut` (`registry/schemas.py`, both `from_attributes`); `OwnerLookupOut` and `look_up(db, case, registry=None) -> OwnerLookupOut` (`registry/lookup.py`); `GET /api/cases/{case_id}/owner`.

- [ ] **Step 1: Write the failing tests**

`review/api/tests/test_owner_lookup.py`:

```python
def approved(make_case, **fields):
    return make_case(status="approved", plate="TEST1234", plate_source="ocr", **fields)


def owner_of(client, case):
    return client.get(f"/api/cases/{case.id}/owner")


def test_the_owner_of_a_registered_plate_is_found_with_the_fine_rule(client, logged_authority, make_case, make_vehicle, fine_rules):
    case = approved(make_case)
    make_vehicle("TEST1234", "car")
    body = owner_of(client, case).json()
    assert (body["plate"], body["found"], body["warnings"]) == ("TEST1234", True, [])
    assert body["owner"] == {
        "full_name": "Lê Văn Chủ", "date_of_birth": "1985-03-12", "id_number": "001085000001",
        "address": "Số 1 đường Thử, phường Trung Tâm, Thành phố Demo", "phone": "0912 345 678", "email": "chu1@example.com",
    }
    assert body["vehicle"] == {"plate": "TEST1234", "plate_display": "TEST1234", "vehicle_type": "car", "brand": "Toyota", "model": "Vios", "color": "Trắng"}
    assert (body["fine_rule"]["provision"], body["fine_rule"]["default_amount"]) == ("Điểm b khoản 9 Điều 6 Nghị định 168/2024/NĐ-CP", 19_000_000)


def test_a_plate_not_registered_is_not_found(client, logged_authority, make_case, fine_rules):
    assert owner_of(client, approved(make_case)).json() == {
        "plate": "TEST1234", "found": False, "owner": None, "vehicle": None, "fine_rule": None, "warnings": [],
    }


def test_the_registers_vehicle_type_decides_the_rule(client, logged_authority, make_case, make_vehicle, fine_rules):
    case = approved(make_case, vehicle_class="car")
    make_vehicle("TEST1234", "truck")
    body = owner_of(client, case).json()
    assert body["warnings"] == ["vehicle_type_mismatch"]
    assert (body["fine_rule"]["vehicle_category"], body["fine_rule"]["min_amount"]) == ("car", 18_000_000)


def test_a_motorcycle_going_the_wrong_way_has_the_motorcycle_rule(client, logged_authority, make_case, make_vehicle, fine_rules):
    case = approved(make_case, violation_type="wrong_way", vehicle_class="motorcycle")
    make_vehicle("TEST1234", "motorcycle")
    rule = owner_of(client, case).json()["fine_rule"]
    assert (rule["provision"], rule["min_amount"], rule["max_amount"]) == ("Khoản 7 Điều 7 Nghị định 168/2024/NĐ-CP", 4_000_000, 6_000_000)


def test_a_missing_fine_rule_is_said(client, logged_authority, make_case, make_vehicle):
    case = approved(make_case)
    make_vehicle("TEST1234", "car")
    body = owner_of(client, case).json()
    assert (body["found"], body["fine_rule"], body["warnings"]) == (True, None, ["no_fine_rule"])


def test_a_pending_case_has_no_owner_to_look_up(client, logged_authority, make_case):
    assert owner_of(client, make_case()).status_code == 409
```

- [ ] **Step 2: Run them to see them fail**

Run: `scripts/server.sh sync && scripts/server.sh review-test tests/test_owner_lookup.py -q`
Expected: `6 failed`: the route does not exist yet.

- [ ] **Step 3: Write the register's bodies, `review/api/src/tvd_review/registry/schemas.py`**

```python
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
```

- [ ] **Step 4: Write `review/api/src/tvd_review/registry/lookup.py`**

```python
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
```

- [ ] **Step 5: Add the route**

In `review/api/src/tvd_review/cases/routes.py`, add to the imports:

```python
from tvd_review.registry.lookup import OwnerLookupOut, look_up
```

and append:

```python
@router.get("/api/cases/{case_id}/owner", response_model=OwnerLookupOut, responses=error_responses(401, 403, 404, 409))
def case_owner(case_id: int, db: Db, user: Authority) -> OwnerLookupOut:
    """The register's answer for the case's confirmed plate: for the authority only (design, Section 6.4)."""
    case = found_case(db, case_id)
    try:
        return look_up(db, case)
    except Conflict as error:
        raise HTTPException(409, str(error)) from None
```

In `review/api/tests/test_access.py`, add to `ACCESS`:

```python
    ("GET", "/api/cases/{case_id}/owner"): "authority",
```

- [ ] **Step 6: Run the tests to see them pass**

Run: `scripts/server.sh sync && scripts/server.sh review-test -q`
Expected: `190 passed`

- [ ] **Step 7: Commit**

```bash
git add review/api/src/tvd_review/registry review/api/src/tvd_review/cases/routes.py review/api/tests/test_access.py \
    review/api/tests/test_owner_lookup.py
git commit -m "Look the owner of a confirmed plate up in the register, with the fine rule"
```

---

### Task 8: Decisions

**Files:**
- Create: `review/api/src/tvd_review/decisions/service.py`
- Modify: `review/api/src/tvd_review/decisions/schemas.py`, `review/api/src/tvd_review/decisions/routes.py`, `review/api/src/tvd_review/cases/routes.py`, `review/api/tests/test_access.py`
- Test: `review/api/tests/test_decisions.py`

**Interfaces:**
- Consumes: `look_up` (Task 7), `transition`, `Conflict`, `Invalid` (Task 6), `legal_bases` (Task 3), `amount_in_words` (Task 1), `VIETNAM` (Task 5), `OwnerOut`, `VehicleOut` (Task 7).
- Produces: `DEMO_NOTICE`; `issue_decision(db, case, user, amount, now) -> Decision`; `DecisionRequest`, `IssuerOut`, `DecisionViolationOut`, `DecisionOut.of(decision)`, `DecisionSummaryOut.of(decision)`, `DecisionPage`; `POST /api/cases/{case_id}/decision` (201), `GET /api/decisions`, `GET /api/decisions/{decision_id}`.

- [ ] **Step 1: Write the failing tests**

`review/api/tests/test_decisions.py`:

```python
from datetime import datetime, timezone

import pytest
from sqlalchemy import select

from tvd_review.accounts.models import Role
from tvd_review.registry.models import Owner


@pytest.fixture
def ready(make_case, make_vehicle, fine_rules):
    """An approved red-light case of a registered car."""
    make_vehicle("TEST1234", "car")
    return make_case(status="approved", plate="TEST1234", plate_source="ocr")


def issue(client, case, amount=19_000_000):
    return client.post(f"/api/cases/{case.id}/decision", json={"amount": amount})


def test_a_decision_copies_everything_it_says(client, logged_authority, ready, clock):
    response = issue(client, ready)
    assert response.status_code == 201
    decision = response.json()
    assert (decision["number"], decision["amount"], decision["amount_in_words"], decision["demo_notice"]) == (
        "1/QĐ-XPHC", 19_000_000, "Mười chín triệu đồng", "BẢN DEMO – KHÔNG CÓ GIÁ TRỊ PHÁP LÝ",
    )
    assert decision["issuer"] == {"full_name": "Nguyễn Văn Thử", "title": "Trưởng phòng", "unit": "Phòng CSGT (giả lập)"}
    assert (decision["owner"]["full_name"], decision["vehicle"]["plate"]) == ("Lê Văn Chủ", "TEST1234")
    violation = decision["violation"]
    assert (violation["case_id"], violation["location"], violation["plate"], violation["description"]) == (
        ready.id, "Ngã tư thử nghiệm", "TEST1234", "Không chấp hành hiệu lệnh của đèn tín hiệu giao thông",
    )
    assert decision["provision"] == "Điểm b khoản 9 Điều 6 Nghị định 168/2024/NĐ-CP"
    assert len(decision["legal_bases"]) == 3
    assert datetime.fromisoformat(decision["issued_at"]) == clock.now


def test_the_case_is_decided_and_its_history_says_so(client, logged_authority, ready):
    number = issue(client, ready).json()["number"]
    case = client.get(f"/api/cases/{ready.id}").json()
    assert (case["status"], case["decision"]["number"]) == ("decided", number)
    assert client.get(f"/api/cases/{ready.id}/events").json()[-1]["data"]["number"] == number


def test_a_case_is_decided_once(client, logged_authority, ready):
    assert issue(client, ready).status_code == 201
    assert issue(client, ready).status_code == 409


def test_an_amount_outside_the_range_is_refused(client, logged_authority, ready):
    response = issue(client, ready, amount=25_000_000)
    assert response.status_code == 422
    assert client.get(f"/api/cases/{ready.id}").json()["status"] == "approved"


def test_a_case_without_a_registered_owner_cannot_be_decided(client, logged_authority, make_case, fine_rules):
    assert issue(client, make_case(status="approved", plate="NOPLATE1")).status_code == 409


def test_numbers_start_again_each_year_in_vietnam(client, make_account, log_in, make_case, make_vehicle, fine_rules, clock):
    make_account(Role.AUTHORITY, username="truongphong")
    make_vehicle("TEST1234", "car")
    cases = [make_case(status="approved", plate="TEST1234") for _ in range(3)]
    clock.now = datetime(2026, 12, 31, 10, 0, tzinfo=timezone.utc)
    log_in("truongphong")
    assert [issue(client, case).json()["number"] for case in cases[:2]] == ["1/QĐ-XPHC", "2/QĐ-XPHC"]
    clock.now = datetime(2026, 12, 31, 17, 30, tzinfo=timezone.utc)  # 00:30 on 1 January 2027 in Vietnam
    assert issue(client, cases[2]).json()["number"] == "1/QĐ-XPHC"


def test_a_decision_keeps_what_it_said_when_the_register_changes(client, logged_authority, ready, db):
    decision_id = issue(client, ready).json()["id"]
    db.scalars(select(Owner)).one().full_name = "Tên Đã Đổi"
    db.commit()
    assert client.get(f"/api/decisions/{decision_id}").json()["owner"]["full_name"] == "Lê Văn Chủ"


def test_decisions_are_listed_newest_first(client, logged_authority, make_case, make_vehicle, fine_rules, clock):
    make_vehicle("TEST1234", "car")
    first, second = make_case(status="approved", plate="TEST1234"), make_case(status="approved", plate="TEST1234")
    issue(client, first)
    clock.advance(minutes=1)
    issue(client, second, amount=18_500_000)
    body = client.get("/api/decisions").json()
    assert body["total"] == 2
    assert [(d["number"], d["case_id"], d["owner_name"], d["plate"], d["violation_type"], d["amount"]) for d in body["items"]] == [
        ("2/QĐ-XPHC", second.id, "Lê Văn Chủ", "TEST1234", "red_light", 18_500_000),
        ("1/QĐ-XPHC", first.id, "Lê Văn Chủ", "TEST1234", "red_light", 19_000_000),
    ]


def test_an_officer_never_sees_a_cases_decision(client, make_account, log_in, ready):
    make_account(Role.AUTHORITY, username="truongphong")
    log_in("truongphong")
    assert issue(client, ready).status_code == 201
    make_account(username="canbo")
    log_in("canbo")
    assert client.get(f"/api/cases/{ready.id}").json()["decision"] is None
    issued = [event for event in client.get(f"/api/cases/{ready.id}/events").json() if event["kind"] == "decision_issued"]
    assert [event["data"] for event in issued] == [{}]  # who issued it and when, never its number or amount


def test_an_unknown_decision_is_not_found(client, logged_authority):
    assert client.get("/api/decisions/99").status_code == 404
```

- [ ] **Step 2: Run them to see them fail**

Run: `scripts/server.sh sync && scripts/server.sh review-test tests/test_decisions.py -q`
Expected: `9 failed, 1 passed`: the routes do not exist yet; `test_an_unknown_decision_is_not_found` passes already, since no route answers.

- [ ] **Step 3: Add the decision bodies**

In `review/api/src/tvd_review/decisions/schemas.py`, the imports become:

```python
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from tvd_review.decisions.models import Decision, FineRule
from tvd_review.decisions.rules import default_amount
from tvd_review.registry.schemas import OwnerOut, VehicleOut
from tvd_review.words import amount_in_words

DEMO_NOTICE = "BẢN DEMO – KHÔNG CÓ GIÁ TRỊ PHÁP LÝ"
```

and append:

```python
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
```

- [ ] **Step 4: Write `review/api/src/tvd_review/decisions/service.py`**

```python
"""Issuing a decision (design, Section 6.5): numbered per year in Vietnam, a copy of everything it says, never edited."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from tvd_review.accounts.models import User
from tvd_review.cases.models import Case, CaseEvent
from tvd_review.cases.review import Conflict, Invalid, transition
from tvd_review.decisions.models import Decision, FineRule
from tvd_review.decisions.rules import legal_bases
from tvd_review.registry.lookup import look_up
from tvd_review.times import VIETNAM

NUMBER_LOCK = 8_100_000  # PostgreSQL advisory lock keys: NUMBER_LOCK + year, so one decision of a year is numbered at a time


def issue_decision(db: Session, case: Case, user: User, amount: int, now: datetime) -> Decision:
    if case.status != "approved":
        raise Conflict("Only an approved case can be decided")
    found = look_up(db, case)
    if not found.found or found.fine_rule is None:
        raise Conflict("The case has no registered owner, or no fine rule applies to it")
    rule = db.get(FineRule, found.fine_rule.id)
    if not rule.min_amount <= amount <= rule.max_amount:
        raise Invalid(f"The amount must be from {rule.min_amount} to {rule.max_amount} dong")
    year = now.astimezone(VIETNAM).year
    db.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": NUMBER_LOCK + year})
    if not transition(db, case.id, ("approved",), {"status": "decided"}):
        raise Conflict("The case is no longer approved")
    sequence = (db.scalar(select(func.max(Decision.sequence)).where(Decision.year == year)) or 0) + 1
    camera = case.segment.camera
    decision = Decision(
        number=f"{sequence}/QĐ-XPHC", year=year, sequence=sequence, case_id=case.id, issuer_id=user.id, issued_at=now,
        issuer={"full_name": user.full_name, "title": user.title, "unit": user.unit},
        owner=found.owner.model_dump(mode="json"), vehicle=found.vehicle.model_dump(mode="json"),
        violation={
            "case_id": case.id, "event_id": case.event_id, "violation_type": case.violation_type, "description": rule.description,
            "trigger_at": case.trigger_at.isoformat(), "camera_id": camera.camera_id, "camera_name": camera.name,
            "location": camera.location, "plate": case.plate,
        },
        fine_rule_id=rule.id, provision=rule.provision, amount=amount, legal_bases=legal_bases(db),
    )
    db.add(decision)
    db.flush()
    event = {"decision_id": decision.id, "number": decision.number, "amount": amount}
    db.add(CaseEvent(case_id=case.id, actor_id=user.id, kind="decision_issued", data=event, at=now))
    db.commit()
    return decision
```

- [ ] **Step 5: Add the routes**

In `review/api/src/tvd_review/decisions/routes.py`, the imports become:

```python
from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Request, status
from sqlalchemy import func, select

from tvd_review.cases.models import Case
from tvd_review.cases.review import Conflict, Invalid
from tvd_review.decisions.models import Decision, FineRule
from tvd_review.decisions.schemas import DecisionOut, DecisionPage, DecisionRequest, DecisionSummaryOut, FineRuleOut
from tvd_review.decisions.service import issue_decision
from tvd_review.dependencies import Authority, Db
from tvd_review.schemas import error_responses
```

and append:

```python
@router.post(
    "/api/cases/{case_id}/decision", status_code=status.HTTP_201_CREATED, response_model=DecisionOut,
    responses=error_responses(401, 403, 404, 409, 422),
)
def issue(case_id: int, body: DecisionRequest, request: Request, db: Db, user: Authority) -> DecisionOut:
    case = db.get(Case, case_id)
    if case is None:
        raise HTTPException(404, f"No case {case_id}")
    try:
        decision = issue_decision(db, case, user, body.amount, request.app.state.clock())
    except Conflict as error:
        raise HTTPException(409, str(error)) from None
    except Invalid as error:
        raise HTTPException(422, str(error)) from None
    return DecisionOut.of(decision)


@router.get("/api/decisions", response_model=DecisionPage, responses=error_responses(401, 403))
def list_decisions(
    db: Db, user: Authority, page: Annotated[int, Query(ge=1)] = 1, page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> DecisionPage:
    """Newest first."""
    total = db.scalar(select(func.count()).select_from(Decision))
    decisions = db.scalars(
        select(Decision).order_by(Decision.issued_at.desc(), Decision.id.desc()).offset((page - 1) * page_size).limit(page_size)
    ).all()
    return DecisionPage(items=[DecisionSummaryOut.of(d) for d in decisions], total=total, page=page, page_size=page_size)


@router.get("/api/decisions/{decision_id}", response_model=DecisionOut, responses=error_responses(401, 403, 404))
def get_decision(decision_id: int, db: Db, user: Authority) -> DecisionOut:
    decision = db.get(Decision, decision_id)
    if decision is None:
        raise HTTPException(404, f"No decision {decision_id}")
    return DecisionOut.of(decision)
```

In `review/api/tests/test_access.py`, add to `ACCESS`:

```python
    ("POST", "/api/cases/{case_id}/decision"): "authority",
    ("GET", "/api/decisions"): "authority",
    ("GET", "/api/decisions/{decision_id}"): "authority",
```

A case's history names its decision: an officer sees that one was issued, never its number or amount. In `review/api/src/tvd_review/cases/routes.py`, `case_events` becomes:

```python
def case_events(case_id: int, db: Db, user: CurrentUser) -> list[CaseEventOut]:
    """The case's audit trail, oldest first. An officer learns that a decision was issued, by whom and when, never
    its number or amount: decisions are the authority's (design, Section 7)."""
    found_case(db, case_id)
    events = db.scalars(select(CaseEvent).where(CaseEvent.case_id == case_id).order_by(CaseEvent.at, CaseEvent.id)).all()
    shown = [CaseEventOut.of(event) for event in events]
    if user.role == Role.AUTHORITY:
        return shown
    return [event.model_copy(update={"data": {}}) if event.kind == "decision_issued" else event for event in shown]
```

- [ ] **Step 6: Run the tests to see them pass**

Run: `scripts/server.sh sync && scripts/server.sh review-test -q`
Expected: `200 passed`

- [ ] **Step 7: Commit**

```bash
git add review/api/src/tvd_review/decisions review/api/src/tvd_review/cases/routes.py review/api/tests/test_access.py review/api/tests/test_decisions.py
git commit -m "Issue numbered penalty decisions that copy what they say"
```

---

### Task 9: The dashboard's figures

**Files:**
- Create: `review/api/src/tvd_review/stats.py`
- Modify: `review/api/src/tvd_review/app.py`, `review/api/tests/test_access.py`
- Test: `review/api/tests/test_stats.py`

**Interfaces:**
- Consumes: `Case`, `Segment`, `IN_PROGRESS`, `Camera` (Part 7), `Decision` (Task 2), `VIETNAM`, `vietnam_day` (Task 5).
- Produces: `GET /api/stats` (`StatsOut`; `decisions` is null for an officer).

- [ ] **Step 1: Write the failing tests**

`review/api/tests/test_stats.py`:

```python
from datetime import datetime, timezone

from conftest import T0
from tvd_review.accounts.models import Role
from tvd_review.cameras.models import Camera
from tvd_review.segments.models import Segment


def figures(client):
    return client.get("/api/stats").json()


def test_cases_are_counted_by_status_type_and_camera(client, logged_officer, make_case, db):
    make_case()
    make_case(status="rejected", violation_type="wrong_way")
    db.add(Camera(camera_id="cam-b", name="Camera B", location="Ngã tư B", active=True))
    segment = Segment(camera_id="cam-b", recorded_at=T0, original_filename="b.mp4", submitted_via="device", created_at=T0, state="done")
    db.add(segment)
    db.commit()
    make_case(segment_id=segment.id, status="decided", plate="TEST1234")
    body = figures(client)
    assert body["cases_by_status"] == {"pending": 1, "approved": 0, "rejected": 1, "decided": 1}
    assert body["cases_by_type"] == {"red_light": 2, "wrong_way": 1}
    assert body["cases_by_camera"] == [
        {"camera_id": "cam-a", "camera_name": "Camera A", "count": 2}, {"camera_id": "cam-b", "camera_name": "Camera B", "count": 1},
    ]


def test_cases_are_counted_on_their_day_in_vietnam(client, logged_officer, make_case):
    make_case(trigger_at=datetime(2026, 11, 18, 18, 0, tzinfo=timezone.utc))  # 01:00 on the 19th in Vietnam
    make_case(trigger_at=datetime(2026, 11, 18, 10, 0, tzinfo=timezone.utc))  # 17:00 on the 18th
    make_case(trigger_at=datetime(2026, 11, 1, 10, 0, tzinfo=timezone.utc))  # older than 14 days
    days = figures(client)["cases_per_day"]
    assert len(days) == 14
    assert days[0] == {"date": "2026-11-06", "count": 0}
    assert days[-2:] == [{"date": "2026-11-18", "count": 1}, {"date": "2026-11-19", "count": 1}]


def test_segments_in_progress_are_counted(client, logged_officer, camera, db):
    for state in ("received", "processing", "done", "failed"):
        db.add(Segment(camera_id="cam-a", recorded_at=T0, original_filename="a.mp4", submitted_via="device", created_at=T0, state=state))
    db.commit()
    assert figures(client)["segments_in_progress"] == 2


def test_decision_figures_are_the_authoritys_only(client, make_account, log_in, make_case, make_vehicle, fine_rules):
    make_vehicle("TEST1234", "car")
    case = make_case(status="approved", plate="TEST1234")
    make_account(Role.AUTHORITY, username="truongphong")
    log_in("truongphong")
    client.post(f"/api/cases/{case.id}/decision", json={"amount": 19_000_000})
    assert figures(client)["decisions"] == {"count": 1, "total_amount": 19_000_000}
    make_account(username="canbo")
    log_in("canbo")
    assert figures(client)["decisions"] is None
```

- [ ] **Step 2: Run them to see them fail**

Run: `scripts/server.sh sync && scripts/server.sh review-test tests/test_stats.py -q`
Expected: `4 failed`: there is no `/api/stats` yet.

- [ ] **Step 3: Write `review/api/src/tvd_review/stats.py`**

```python
"""GET /api/stats: the dashboard's figures (design, Section 7). Days are Vietnam's."""

from __future__ import annotations

import datetime as dt

from fastapi import APIRouter, Request
from pydantic import BaseModel
from sqlalchemy import func, select

from tvd_review.accounts.models import Role
from tvd_review.cameras.models import Camera
from tvd_review.cases.models import STATUSES, Case
from tvd_review.decisions.models import Decision
from tvd_review.dependencies import CurrentUser, Db
from tvd_review.schemas import error_responses
from tvd_review.segments.models import IN_PROGRESS, Segment
from tvd_review.times import VIETNAM, vietnam_day

DAYS = 14

router = APIRouter(tags=["stats"])


class CasesByStatus(BaseModel):
    pending: int
    approved: int
    rejected: int
    decided: int


class CasesByType(BaseModel):
    red_light: int
    wrong_way: int


class CameraCount(BaseModel):
    camera_id: str
    camera_name: str
    count: int


class DayCount(BaseModel):
    date: dt.date  # a day in +07:00
    count: int


class DecisionTotals(BaseModel):
    count: int
    total_amount: int


class StatsOut(BaseModel):
    cases_by_status: CasesByStatus
    cases_by_type: CasesByType
    cases_by_camera: list[CameraCount]
    cases_per_day: list[DayCount]  # the last 14 days, oldest first, days without cases included
    segments_in_progress: int
    decisions: DecisionTotals | None  # null for an officer


@router.get("/api/stats", response_model=StatsOut, responses=error_responses(401))
def stats(request: Request, db: Db, user: CurrentUser) -> StatsOut:
    by_status = dict.fromkeys(STATUSES, 0) | dict(db.execute(select(Case.status, func.count()).group_by(Case.status)).all())
    by_type = {"red_light": 0, "wrong_way": 0} | dict(db.execute(select(Case.violation_type, func.count()).group_by(Case.violation_type)).all())
    count = func.count(Case.id)
    by_camera = db.execute(
        select(Camera.camera_id, Camera.name, count)
        .join(Segment, Segment.camera_id == Camera.camera_id).join(Case, Case.segment_id == Segment.id)
        .group_by(Camera.camera_id, Camera.name).order_by(count.desc(), Camera.camera_id)
    ).all()
    today = request.app.state.clock().astimezone(VIETNAM).date()
    days = [today - dt.timedelta(days=DAYS - 1 - index) for index in range(DAYS)]
    day = vietnam_day(Case.trigger_at)
    per_day = dict(db.execute(select(day, func.count()).where(day >= days[0]).group_by(day)).all())
    in_progress = db.scalar(select(func.count()).select_from(Segment).where(Segment.state.in_(IN_PROGRESS)))
    decisions = None
    if user.role == Role.AUTHORITY:
        issued, total = db.execute(select(func.count(Decision.id), func.coalesce(func.sum(Decision.amount), 0))).one()
        decisions = DecisionTotals(count=issued, total_amount=total)
    return StatsOut(
        cases_by_status=CasesByStatus(**by_status), cases_by_type=CasesByType(**by_type),
        cases_by_camera=[CameraCount(camera_id=camera_id, camera_name=name, count=n) for camera_id, name, n in by_camera],
        cases_per_day=[DayCount(date=d, count=per_day.get(d, 0)) for d in days],
        segments_in_progress=in_progress, decisions=decisions,
    )
```

- [ ] **Step 4: Add the router and its access rule**

In `review/api/src/tvd_review/app.py`, add after the other router imports:

```python
from tvd_review.stats import router as stats_router
```

and after `app.include_router(decisions_router)`:

```python
    app.include_router(stats_router)
```

In `review/api/tests/test_access.py`, add to `ACCESS`:

```python
    ("GET", "/api/stats"): "logged_in",
```

- [ ] **Step 5: Run the tests to see them pass**

Run: `scripts/server.sh sync && scripts/server.sh review-test -q`
Expected: `204 passed`. With this task every operation of the contract exists: `test_contract.py` compares all 22.

- [ ] **Step 6: Commit**

```bash
git add review/api/src/tvd_review/stats.py review/api/src/tvd_review/app.py review/api/tests/test_access.py review/api/tests/test_stats.py
git commit -m "Count the dashboard's figures, decisions for the authority only"
```

---

### Task 10: Run it for real on the server

**Files:** none (a check of Tasks 1 to 9 together, on the cases Part 7's real run imported).

**Interfaces:**
- Consumes: the `review` database of Part 7's Task 13 (two done segments of `traffic_video_modified`, two cases each), its storage in `outputs/review-dev/storage`, and `outputs/review-dev/dev.env`.
- Produces: the database migrated to 0003, the fine rules, a register of 300 generated vehicles plus the plates the OCR read in those cases, one approved case decided as `1/QĐ-XPHC`, one rejected case; nothing left running.

Real plates must not reach this machine's terminal: the plates the OCR read go from the database to a file on the server, and the commands print counts, states and generated names only.

- [ ] **Step 1: Install, migrate, load the fine rules**

```bash
scripts/server.sh sync
scripts/server.sh review "pip install -q -e 'review/api[dev]'"
scripts/server.sh review "set -a && . outputs/review-dev/dev.env && set +a && alembic -c review/api/alembic.ini upgrade head 2>&1 | tail -1"
scripts/server.sh review "set -a && . outputs/review-dev/dev.env && set +a && python -m tvd_review.cli load-fine-rules review/config/fine_rules.yaml"
```

Expected: `Running upgrade 0002 -> 0003, The audit trail, the register, fine rules, legal bases and decisions (Part 8).`, then the four `added …` lines and `legal bases: 3`.

- [ ] **Step 2: Generate the register, with the plates the OCR read**

The test plates file is made on the server, from the cases already there, and stays in its `review/local/` (never synced, never in git).

```bash
scripts/server.sh run "mkdir -p review/local && { echo plate,vehicle_type; docker exec tvd-review-testdb psql -U postgres -d review -tA -F, -c \"SELECT DISTINCT ocr_text, CASE WHEN vehicle_class IN ('car', 'bus', 'truck', 'motorcycle') THEN vehicle_class ELSE 'car' END FROM review.cases WHERE ocr_text IS NOT NULL\"; } > review/local/test_plates.csv && echo \$((\$(wc -l < review/local/test_plates.csv) - 1)) test plates"
scripts/server.sh review "set -a && . outputs/review-dev/dev.env && set +a && python -m tvd_review.cli generate-register --count 300 --seed 2026"
```

Expected: `<n> test plates` (the texts the OCR read, sure or not: a reviewer would confirm them), then `added <300 + n> vehicles (<n> test plates, seed 2026)`.

- [ ] **Step 3: Start the API, and review, look up, decide and reject through it**

```bash
scripts/server.sh review "set -a && . outputs/review-dev/dev.env && set +a && (nohup uvicorn --factory tvd_review.main:build --host 127.0.0.1 --port 8051 < /dev/null > outputs/review-dev/api.log 2>&1 & echo \$! > outputs/review-dev/api.pid)"
scripts/server.sh review "sleep 3; python - <<'EOF'
import httpx2

api = httpx2.Client(base_url='http://127.0.0.1:8051')
assert api.post('/api/auth/login', json={'username': 'truongphong', 'password': 'doi-mat-khau-nay'}).status_code == 200
pending = api.get('/api/cases', params={'status': 'pending'}).json()['items']
print('pending cases:', len(pending))
read = next((case for case in pending if case['ocr_status'] == 'read'), None) or next(case for case in pending if case['ocr_text'])
approved = api.post(f\"/api/cases/{read['id']}/approve\", json={'plate': read['ocr_text']}).json()
print('approved:', approved['status'], approved['plate_source'])
owner = api.get(f\"/api/cases/{read['id']}/owner\").json()
print('owner found:', owner['found'], '| name:', owner['owner']['full_name'], '| vehicle:', owner['vehicle']['vehicle_type'], '| warnings:', owner['warnings'])
rule = owner['fine_rule']
decision = api.post(f\"/api/cases/{read['id']}/decision\", json={'amount': rule['default_amount']}).json()
print('decision:', decision['number'], decision['amount'], decision['amount_in_words'], '| bases:', len(decision['legal_bases']))
print('case now:', api.get(f\"/api/cases/{read['id']}\").json()['status'])
other = next(case for case in pending if case['id'] != read['id'])
rejected = api.post(f\"/api/cases/{other['id']}/reject\", json={'reason': 'Thử bác bỏ trong lần chạy thật'}).json()
print('rejected:', rejected['status'], '| evidence deleted:', rejected['evidence']['deleted'], '| case', other['id'])
print('stats:', api.get('/api/stats').json()['cases_by_status'], api.get('/api/stats').json()['decisions'])
EOF"
```

Expected, line by line (the generated name depends on the run; `reviewer` instead of `ocr` when no plate was read with certainty):
```
pending cases: 4
approved: approved ocr
owner found: True | name: <a generated Vietnamese name> | vehicle: car | warnings: []
decision: 1/QĐ-XPHC 19000000 Mười chín triệu đồng | bases: 3
case now: decided
rejected: rejected | evidence deleted: True | case <id>
stats: {'pending': 2, 'approved': 0, 'rejected': 1, 'decided': 1} {'count': 1, 'total_amount': 19000000}
```

A motorcycle in the register gives `5000000 Năm triệu đồng` instead.

- [ ] **Step 4: Check that the rejected case's files are gone, then stop the API**

```bash
scripts/server.sh run "ls outputs/review-dev/storage/cases/"
scripts/server.sh run "kill \$(cat outputs/review-dev/api.pid) && rm outputs/review-dev/api.pid; sleep 1; curl -s -o /dev/null -w '%{http_code}\n' localhost:8051/api/health || true"
```

Expected: the folders of the cases still kept (three of the four: not the rejected one), then `000`.

- [ ] **Step 5: Run the whole suite once more, then merge**

Run: `scripts/server.sh review-test -q`
Expected: `204 passed`

```bash
git switch main
git merge --ff-only review/part-8
git branch -d review/part-8
```

# Review App, Part 7: Intake and Processing Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Camera segments come in and become cases. The app knows its cameras; a segment is uploaded by the authority or by a device with the camera key; a separate worker sends it to the detection service, follows the job, and imports each record as a pending case with its evidence files copied; the segment pages and the evidence files are served; the health report includes the detection service; and a recorded client replays saved results so that the app runs offline.

**Architecture:** New packages inside `tvd_review`: `cameras`, `segments`, `cases` (the table and its summary only; review is Part 8) and `detection` (the `DetectionClient` interface with an HTTP and a recorded implementation). `Storage` keeps the app's files under one folder. `Worker` is a process of its own (`python -m tvd_review.worker`) that shares the database with the API. Tests use `FakeDetectionClient`, an in-memory detection service whose jobs move only when a test says so.

**Tech Stack:** As Part 6, plus httpx2 (the detection client) and python-multipart (FastAPI's uploads).

**Spec:** `docs/superpowers/specs/2026-11-19-review-app-design.md` (Sections 6.1, 6.2, 8.1, 8.5, 9, 10, 11). **Contract:** `review/contract/openapi.yaml`. **The detection service's API:** `src/tvd/service/api.py`; its records: `docs/event_schema.md` (version 2).

**Builds on:** Part 6 (`docs/superpowers/plans/2026-11-19-review-part-6-api-foundations.md`), merged on `main`: 45 tests.

**Status:** written on 2026-11-19 from the Part 6 code, the detection service's code and a probe of httpx2 2.16.2 and Starlette 1.10 on ai_server_2, then executed the same day exactly as written, task by task on branch `review/part-7`: every failing run and every passing run gave the output written here, 117 tests at the end, with no change to the plan. Task 13 ran against the real detection service: `traffic_video_modified.mp4` went through `received`, `processing` (tracking, camera motion, evidence) to `done` with 2 cases, twice (sent by the authority, then as a device), and its recording has 12 files; the recorded client replayed it (2 records, event ids renamed). Installed then: python-multipart 0.0.34.

## Global Constraints

- Everything from Part 6's Global Constraints still holds (Python 3.11, schema `review`, settings only from `REVIEW_*`, errors as `{"detail": ...}`, every route in the contract, tests on ai_server_2, no `Co-Authored-By`).
- Segment states: `received → queued → processing → importing → done | failed` (design, Section 6.2). Case status on import: `pending`.
- The upload limit is the detection service's: 4096 MB (`max_upload_mb`).
- Files are served only through the API, after the session is checked, with HTTP range requests (design, Section 8.5).
- Evidence file names in a case folder follow the contract's `EvidenceFileName`: `clip.mp4`, `<role>.jpg`, `plate.png`.
- The detection service is never reached from a test: tests use `FakeDetectionClient` or httpx2's `MockTransport`.
- Real plates never appear in a test or in this plan's expected output: fakes use texts like `TEST1234`, and the real run prints counts.

## Review Focus

- A clip sent twice (the camera simulator re-sends whole clips): two segments, two jobs, and its cases twice, never merged (Task 9, `test_a_clip_sent_twice_gives_its_cases_twice`).
- A worker stopped halfway through an import: on restart it skips the cases it imported and fetches the rest (Task 9, `test_an_import_stopped_halfway_goes_on_where_it_was`).
- The detection service down when a segment arrives: the upload is accepted and the segment waits as `received` (Task 6, `test_a_segment_is_accepted_while_the_detection_service_is_down`; Task 8, `test_a_segment_waits_while_the_service_is_down`).
- A file name with folders or unusual characters (`../../evil.mp4`, Vietnamese letters): stored inside the segment's folder under a safe name (Task 3, `test_a_file_name_stays_in_its_folder`; Task 6, `test_a_file_name_with_folders_stays_in_the_segment_folder`).
- A job the service deleted after 7 days: the segment fails with that reason instead of waiting for ever (Task 8, `test_a_job_the_service_deleted_fails_the_segment`; Task 9, `test_results_the_service_deleted_fail_the_segment`).

## File Structure

```
review/
  config/cameras.yaml                  the app's cameras: the detection service's ids, names, fictitious locations
  api/
    pyproject.toml                     + httpx2 and python-multipart at run time
    migrations/versions/0002_segments_and_cases.py
    src/tvd_review/
      settings.py                      + storage folder, detection mode and URL, recordings, camera key, upload limit, worker pause
      storage.py                       Storage (the app's files), safe_name, TooLarge, EmptyUpload
      all_models.py                    + cameras, segments, cases
      app.py                           + the detection client, the storage, the routers, the upload limit
      dependencies.py                  + AuthorityOrDevice
      health.py                        + DetectionCheck
      cli.py                           + load-cameras, export-recording
      worker.py                        Worker (submit, follow, import), run(), python -m tvd_review.worker
      accounts/schemas.py              + AccountRef
      cameras/   models.py (Camera)  loader.py (load_cameras)  schemas.py (CameraOut)  routes.py (GET /api/cameras)
      segments/  models.py (Segment)  schemas.py (SegmentOut, SegmentDetail, SegmentPage)  routes.py (the segment routes)
      cases/     models.py (Case)  schemas.py (CaseSummary)  records.py (record to case, file names)  routes.py (GET /api/cases/{id}/files/{name})
      detection/ __init__.py (build_detection)  client.py (the interface)  http.py  recorded.py  export.py
    tests/
      fakes.py                         CAMERA_KEY, FakeDetectionClient, make_record
      conftest.py                      + storage folder and camera key in the settings, the fake client, a camera
      test_storage.py  test_detection_http.py  test_cameras.py  test_upload.py  test_segments.py
      test_worker.py  test_case_files.py  test_recorded.py
      test_settings.py  test_tables.py  test_health.py  test_access.py      (extended)
```

---

### Task 0: Branch

- [ ] **Step 1: Start the branch**

```bash
git switch main
git switch -c review/part-7
```

Expected: `Switched to a new branch 'review/part-7'`

---

### Task 1: Settings and dependencies

**Files:**
- Modify: `review/api/pyproject.toml`
- Modify: `review/api/src/tvd_review/settings.py`
- Test: `review/api/tests/test_settings.py`

**Interfaces:**
- Produces: `Settings.storage_dir: Path`, `detection_mode: Literal["http", "recorded"]`, `detection_url: str`, `recordings_dir: Path`, `camera_key: str | None` (16 characters at least), `max_upload_mb: int`, `worker_interval_seconds: float`.

- [ ] **Step 1: Add the run-time dependencies**

In `review/api/pyproject.toml`, the `dependencies` list becomes:

```toml
dependencies = [
    "fastapi>=0.162",
    "uvicorn>=0.54",
    "sqlalchemy>=2.0.36",
    "alembic>=1.14",
    "psycopg[binary]>=3.2",
    "pydantic>=2.9",
    "pydantic-settings>=2.6",
    "pwdlib[argon2]>=0.2.1",
    "pyyaml>=6.0",
    "httpx2>=2.16",  # the detection client (Part 7)
    "python-multipart>=0.0.20",  # FastAPI reads uploads with it (Part 7)
]
```

Run: `scripts/server.sh sync && scripts/server.sh review "pip install -q -e 'review/api[dev]' && pip list 2>/dev/null | grep -iE '^(httpx2|python-multipart) '"`
Expected: two lines, `httpx2 2.16.<n>` and `python-multipart 0.0.<n>`.

- [ ] **Step 2: Write the failing tests**

Append to `review/api/tests/test_settings.py`:

```python
def test_part_7_defaults_follow_the_design():
    settings = Settings(database_url=URL, _env_file=None)
    assert settings.detection_mode == "http"
    assert settings.detection_url == "http://127.0.0.1:8040"
    assert settings.max_upload_mb == 4096
    assert settings.worker_interval_seconds == 5
    assert settings.camera_key is None


def test_a_short_camera_key_is_refused():
    with pytest.raises(ValidationError, match="camera_key"):
        Settings(database_url=URL, camera_key="ngan-qua", _env_file=None)


def test_only_the_two_detection_modes_are_known():
    with pytest.raises(ValidationError, match="detection_mode"):
        Settings(database_url=URL, detection_mode="magic", _env_file=None)
```

- [ ] **Step 3: Run them to see them fail**

Run: `scripts/server.sh sync && scripts/server.sh review-test tests/test_settings.py -q`
Expected: `3 failed, 4 passed`: an `AttributeError` for `detection_mode`, and `DID NOT RAISE` twice (unknown fields are ignored so far).

- [ ] **Step 4: Add the settings**

In `review/api/src/tvd_review/settings.py`, the imports become:

```python
from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict
```

and these fields follow `cookie_secure`, inside `Settings`:

```python
    storage_dir: Path = Field(
        default=Path("outputs/review-storage"),
        description="The app's own files: segments/<id>/ and cases/<id>/ (design, Section 8.5)",
    )
    detection_mode: Literal["http", "recorded"] = Field(
        default="http", description="http: the detection service; recorded: saved results replayed, for the offline demo"
    )
    detection_url: str = Field(
        default="http://127.0.0.1:8040", description="The detection service; http://tvd-service:8040 in the compose project"
    )
    recordings_dir: Path = Field(
        default=Path("review/local/recordings"), description="The recorded client's results, one folder per video"
    )
    camera_key: str | None = Field(
        default=None, min_length=16,
        description="The devices' key for POST /api/segments, in the X-Camera-Key header; without one, devices are refused",
    )
    max_upload_mb: int = Field(default=4096, gt=0, description="The largest segment: the detection service's limit")
    worker_interval_seconds: float = Field(default=5, gt=0, description="The worker's pause between two rounds")
```

- [ ] **Step 5: Run the tests to see them pass**

Run: `scripts/server.sh sync && scripts/server.sh review-test -q`
Expected: `48 passed`

- [ ] **Step 6: Commit**

```bash
git add review/api/pyproject.toml review/api/src/tvd_review/settings.py review/api/tests/test_settings.py
git commit -m "Give the review API its storage, detection and device settings"
```

---

### Task 2: Cameras, segments and cases tables

**Files:**
- Create: `review/api/src/tvd_review/cameras/__init__.py`, `cameras/models.py`
- Create: `review/api/src/tvd_review/segments/__init__.py`, `segments/models.py`
- Create: `review/api/src/tvd_review/cases/__init__.py`, `cases/models.py`
- Modify: `review/api/src/tvd_review/all_models.py`
- Create: `review/api/migrations/versions/0002_segments_and_cases.py`
- Test: `review/api/tests/test_tables.py`

**Interfaces:**
- Consumes: `Base` (`tvd_review.db`), `User` (`tvd_review.accounts.models`).
- Produces: `Camera(camera_id, name, location, active)`; `Segment` with the columns of the design's ERD, `camera` and `submitter` relationships, and the constants `STATES`, `IN_PROGRESS`; `Case` with every column of the ERD (the review columns stay empty until Part 8), `segment` and `reviewer` relationships. `created_at` and `finished_at` are set by the code, from the app's clock.

- [ ] **Step 1: Write the failing tests**

Append to `review/api/tests/test_tables.py`:

```python
from datetime import datetime, timezone

from tvd_review.cameras.models import Camera
from tvd_review.cases.models import Case
from tvd_review.segments.models import Segment

T0 = datetime(2026, 11, 19, 7, 0, tzinfo=timezone.utc)


def a_camera_and_segment(db, **fields):
    db.add(Camera(camera_id="cam-a", name="Camera A", location="Ngã tư thử nghiệm", active=True))
    segment = Segment(camera_id="cam-a", recorded_at=T0, original_filename="a.mp4", submitted_via="web", created_at=T0, **fields)
    db.add(segment)
    return segment


def a_case(segment, **fields):
    values = dict(
        segment_id=segment.id, event_id="evt-1", violation_type="red_light", vehicle_class="car", trigger_at=T0,
        why="Crossed the stop line", ocr_status="read", record={},
    )
    return Case(**{**values, **fields})


def test_a_segment_state_must_be_known(db):
    a_camera_and_segment(db, state="lost")
    with pytest.raises(IntegrityError, match="ck_segments_state_known"):
        db.commit()


def test_an_event_is_imported_once(db):
    segment = a_camera_and_segment(db)
    db.flush()
    db.add_all([a_case(segment), a_case(segment)])
    with pytest.raises(IntegrityError, match="uq_cases_event_id"):
        db.commit()


def test_a_case_status_must_be_known(db):
    segment = a_camera_and_segment(db)
    db.flush()
    db.add(a_case(segment, status="maybe"))
    with pytest.raises(IntegrityError, match="ck_cases_status_known"):
        db.commit()
```

- [ ] **Step 2: Run them to see them fail**

Run: `scripts/server.sh sync && scripts/server.sh review-test tests/test_tables.py -q`
Expected: an error while collecting, ending with `ModuleNotFoundError: No module named 'tvd_review.cameras'`

- [ ] **Step 3: Write the camera table**

`review/api/src/tvd_review/cameras/__init__.py`:

```python
"""The app's cameras (Part 7)."""
```

`review/api/src/tvd_review/cameras/models.py`:

```python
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
```

- [ ] **Step 4: Write the segment table**

`review/api/src/tvd_review/segments/__init__.py`:

```python
"""Camera segments and their way through the detection service (Part 7)."""
```

`review/api/src/tvd_review/segments/models.py`:

```python
"""A segment: one video a camera sent, and its way through the detection service (design, Section 6.2)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from tvd_review.accounts.models import User
from tvd_review.cameras.models import Camera
from tvd_review.db import Base

STATES = ("received", "queued", "processing", "importing", "done", "failed")
IN_PROGRESS = ("received", "queued", "processing", "importing")


class Segment(Base):
    __tablename__ = "segments"
    __table_args__ = (
        CheckConstraint("state IN ('received', 'queued', 'processing', 'importing', 'done', 'failed')", name="state_known"),
        CheckConstraint("submitted_via IN ('web', 'device')", name="submitted_via_known"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    camera_id: Mapped[str] = mapped_column(ForeignKey("review.cameras.camera_id"), index=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))  # the first frame, with its time zone
    original_filename: Mapped[str] = mapped_column(String(255))  # as sent, for people; the file itself has a safe name
    video_path: Mapped[str] = mapped_column(String(512), default="")  # relative to the storage folder
    size_bytes: Mapped[int] = mapped_column(BigInteger, default=0)
    submitted_via: Mapped[str] = mapped_column(String(8))  # web (the simulator page) or device (the camera key)
    submitted_by: Mapped[int | None] = mapped_column(ForeignKey("review.users.id", ondelete="SET NULL"))
    state: Mapped[str] = mapped_column(String(16), default="received", index=True)
    stage: Mapped[str | None] = mapped_column(String(32))  # the detection service's stage while processing
    frames_done: Mapped[int] = mapped_column(Integer, default=0)
    frames_total: Mapped[int] = mapped_column(Integer, default=0)
    service_job_id: Mapped[str | None] = mapped_column(String(64))
    failure: Mapped[str | None] = mapped_column(Text)
    case_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    camera: Mapped[Camera] = relationship(lazy="joined")
    submitter: Mapped[User | None] = relationship(lazy="joined")
```

- [ ] **Step 5: Write the case table**

`review/api/src/tvd_review/cases/__init__.py`:

```python
"""Candidate violations: imported in Part 7, reviewed in Part 8."""
```

`review/api/src/tvd_review/cases/models.py`:

```python
"""A case: one candidate violation from the detection service, and its review (design, Sections 6.3 and 8.1).
Part 7 imports cases as pending; the review columns are filled by Part 8."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, Float, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from tvd_review.accounts.models import User
from tvd_review.db import Base
from tvd_review.segments.models import Segment

STATUSES = ("pending", "approved", "rejected", "decided")


class Case(Base):
    __tablename__ = "cases"
    __table_args__ = (
        CheckConstraint("status IN ('pending', 'approved', 'rejected', 'decided')", name="status_known"),
        CheckConstraint("violation_type IN ('red_light', 'wrong_way')", name="violation_type_known"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    segment_id: Mapped[int] = mapped_column(ForeignKey("review.segments.id"), index=True)
    event_id: Mapped[str] = mapped_column(String(160), unique=True)  # the service's id: an event is imported once
    violation_type: Mapped[str] = mapped_column(String(16))
    vehicle_class: Mapped[str] = mapped_column(String(16))  # the detector's class: car, motorcycle, bus, truck, bicycle
    trigger_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    start_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    end_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    why: Mapped[str] = mapped_column(Text)
    needs_attention: Mapped[list[str]] = mapped_column(JSONB, default=list)
    signal_source: Mapped[str | None] = mapped_column(String(32))
    ocr_status: Mapped[str] = mapped_column(String(16))
    ocr_text: Mapped[str | None] = mapped_column(String(32))
    ocr_agreement: Mapped[float | None] = mapped_column(Float)
    plate: Mapped[str | None] = mapped_column(String(12))  # the confirmed plate, normalised (Part 8)
    plate_source: Mapped[str | None] = mapped_column(String(8))
    status: Mapped[str] = mapped_column(String(16), default="pending", index=True)
    reviewer_id: Mapped[int | None] = mapped_column(ForeignKey("review.users.id", ondelete="SET NULL"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    notes: Mapped[str | None] = mapped_column(Text)
    reject_reason: Mapped[str | None] = mapped_column(Text)
    evidence: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)  # the names of its files in its folder
    record: Mapped[dict[str, Any]] = mapped_column(JSONB)  # the service's whole record: settings, models, versions

    segment: Mapped[Segment] = relationship(lazy="joined")
    reviewer: Mapped[User | None] = relationship(lazy="joined")
```

- [ ] **Step 6: List the new modules**

`review/api/src/tvd_review/all_models.py` becomes:

```python
"""Imports every module that defines tables, so that ``Base.metadata`` holds them all, for Alembic and the tests.
Each part that adds tables adds its module here."""

from tvd_review.accounts import models as accounts_models  # noqa: F401
from tvd_review.cameras import models as cameras_models  # noqa: F401
from tvd_review.cases import models as cases_models  # noqa: F401
from tvd_review.segments import models as segments_models  # noqa: F401
```

- [ ] **Step 7: Write the migration**

`review/api/migrations/versions/0002_segments_and_cases.py`:

```python
"""Cameras, segments and cases (Part 7).

Revision ID: 0002
Revises: 0001
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "cameras",
        sa.Column("camera_id", sa.String(64), nullable=False),
        sa.Column("name", sa.String(128), nullable=False),
        sa.Column("location", sa.String(256), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("camera_id", name=op.f("pk_cameras")),
        schema="review",
    )
    op.create_table(
        "segments",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("camera_id", sa.String(64), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("original_filename", sa.String(255), nullable=False),
        sa.Column("video_path", sa.String(512), nullable=False),
        sa.Column("size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("submitted_via", sa.String(8), nullable=False),
        sa.Column("submitted_by", sa.Integer(), nullable=True),
        sa.Column("state", sa.String(16), nullable=False),
        sa.Column("stage", sa.String(32), nullable=True),
        sa.Column("frames_done", sa.Integer(), nullable=False),
        sa.Column("frames_total", sa.Integer(), nullable=False),
        sa.Column("service_job_id", sa.String(64), nullable=True),
        sa.Column("failure", sa.Text(), nullable=True),
        sa.Column("case_count", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "state IN ('received', 'queued', 'processing', 'importing', 'done', 'failed')", name=op.f("ck_segments_state_known")
        ),
        sa.CheckConstraint("submitted_via IN ('web', 'device')", name=op.f("ck_segments_submitted_via_known")),
        sa.ForeignKeyConstraint(["camera_id"], ["review.cameras.camera_id"], name=op.f("fk_segments_camera_id_cameras")),
        sa.ForeignKeyConstraint(
            ["submitted_by"], ["review.users.id"], name=op.f("fk_segments_submitted_by_users"), ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_segments")),
        schema="review",
    )
    op.create_index(op.f("ix_segments_camera_id"), "segments", ["camera_id"], schema="review")
    op.create_index(op.f("ix_segments_state"), "segments", ["state"], schema="review")
    op.create_table(
        "cases",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("segment_id", sa.Integer(), nullable=False),
        sa.Column("event_id", sa.String(160), nullable=False),
        sa.Column("violation_type", sa.String(16), nullable=False),
        sa.Column("vehicle_class", sa.String(16), nullable=False),
        sa.Column("trigger_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("start_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("end_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("why", sa.Text(), nullable=False),
        sa.Column("needs_attention", postgresql.JSONB(), nullable=False),
        sa.Column("signal_source", sa.String(32), nullable=True),
        sa.Column("ocr_status", sa.String(16), nullable=False),
        sa.Column("ocr_text", sa.String(32), nullable=True),
        sa.Column("ocr_agreement", sa.Float(), nullable=True),
        sa.Column("plate", sa.String(12), nullable=True),
        sa.Column("plate_source", sa.String(8), nullable=True),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("reviewer_id", sa.Integer(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("reject_reason", sa.Text(), nullable=True),
        sa.Column("evidence", postgresql.JSONB(), nullable=False),
        sa.Column("record", postgresql.JSONB(), nullable=False),
        sa.CheckConstraint("status IN ('pending', 'approved', 'rejected', 'decided')", name=op.f("ck_cases_status_known")),
        sa.CheckConstraint("violation_type IN ('red_light', 'wrong_way')", name=op.f("ck_cases_violation_type_known")),
        sa.ForeignKeyConstraint(["segment_id"], ["review.segments.id"], name=op.f("fk_cases_segment_id_segments")),
        sa.ForeignKeyConstraint(["reviewer_id"], ["review.users.id"], name=op.f("fk_cases_reviewer_id_users"), ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_cases")),
        sa.UniqueConstraint("event_id", name=op.f("uq_cases_event_id")),
        schema="review",
    )
    op.create_index(op.f("ix_cases_segment_id"), "cases", ["segment_id"], schema="review")
    op.create_index(op.f("ix_cases_status"), "cases", ["status"], schema="review")


def downgrade() -> None:
    op.drop_index(op.f("ix_cases_status"), table_name="cases", schema="review")
    op.drop_index(op.f("ix_cases_segment_id"), table_name="cases", schema="review")
    op.drop_table("cases", schema="review")
    op.drop_index(op.f("ix_segments_state"), table_name="segments", schema="review")
    op.drop_index(op.f("ix_segments_camera_id"), table_name="segments", schema="review")
    op.drop_table("segments", schema="review")
    op.drop_table("cameras", schema="review")
```

- [ ] **Step 8: Run the tests to see them pass**

Run: `scripts/server.sh sync && scripts/server.sh review-test -q`
Expected: `51 passed`. `test_migrations_create_exactly_the_tables_of_the_models` now compares the three new tables too.

- [ ] **Step 9: Commit**

```bash
git add review/api/src/tvd_review/cameras review/api/src/tvd_review/segments review/api/src/tvd_review/cases \
    review/api/src/tvd_review/all_models.py review/api/migrations/versions/0002_segments_and_cases.py review/api/tests/test_tables.py
git commit -m "Add the review tables of cameras, segments and cases"
```

---

### Task 3: The app's files

**Files:**
- Create: `review/api/src/tvd_review/storage.py`
- Test: `review/api/tests/test_storage.py`

**Interfaces:**
- Produces: `Storage(root: Path)` with `path(relative: str) -> Path`, `segment_video(segment_id: int, filename: str) -> str` and `case_file(case_id: int, name: str) -> str` (static, relative paths), `save(source: BinaryIO, relative: str, max_bytes: int) -> int`, `delete_folder(relative: str) -> None`; `safe_name(filename: str) -> str`; the exceptions `TooLarge` and `EmptyUpload`.

- [ ] **Step 1: Write the failing tests**

`review/api/tests/test_storage.py`:

```python
import io

import pytest

from tvd_review.storage import EmptyUpload, Storage, TooLarge, safe_name


def test_save_copies_the_upload_and_returns_its_size(tmp_path):
    storage = Storage(tmp_path)
    assert storage.save(io.BytesIO(b"x" * 3000), "segments/1/a.mp4", max_bytes=4000) == 3000
    assert (tmp_path / "segments/1/a.mp4").read_bytes() == b"x" * 3000


def test_an_upload_over_the_limit_leaves_nothing(tmp_path):
    with pytest.raises(TooLarge):
        Storage(tmp_path).save(io.BytesIO(b"x" * 5000), "segments/1/a.mp4", max_bytes=4000)
    assert not (tmp_path / "segments/1/a.mp4").exists()


def test_an_empty_upload_is_refused(tmp_path):
    with pytest.raises(EmptyUpload):
        Storage(tmp_path).save(io.BytesIO(b""), "segments/1/a.mp4", max_bytes=4000)
    assert not (tmp_path / "segments/1/a.mp4").exists()


@pytest.mark.parametrize(
    "given, kept",
    [("../../etc/passwd", "passwd"), ("C:\\videos\\cam 1.mp4", "cam_1.mp4"), ("Đường 1.mp4", "___ng_1.mp4"), ("..", "video.mp4")],
)
def test_a_file_name_stays_in_its_folder(given, kept):
    assert safe_name(given) == kept


def test_a_segment_video_is_kept_in_its_segment_folder():
    assert Storage.segment_video(7, "../x.mp4") == "segments/7/x.mp4"
    assert Storage.case_file(3, "clip.mp4") == "cases/3/clip.mp4"
```

- [ ] **Step 2: Run them to see them fail**

Run: `scripts/server.sh sync && scripts/server.sh review-test tests/test_storage.py -q`
Expected: `ModuleNotFoundError: No module named 'tvd_review.storage'`

- [ ] **Step 3: Write `review/api/src/tvd_review/storage.py`**

```python
"""The app's own files, under one folder (design, Section 8.5): ``segments/<id>/<file>``, each video as it came, and
``cases/<id>/``, the evidence copied from the detection service, which deletes its own after 7 days. The database
keeps paths relative to this folder, so that the folder can move."""

from __future__ import annotations

import re
import shutil
from pathlib import Path
from typing import BinaryIO

CHUNK_BYTES = 1 << 20


class TooLarge(Exception):
    """The upload is larger than the limit."""


class EmptyUpload(Exception):
    """The upload has no bytes."""


def safe_name(filename: str) -> str:
    """A file name that stays in its folder: no folders, and only letters, digits, dots, dashes and underscores."""
    name = filename.replace("\\", "/").rsplit("/", 1)[-1]
    name = re.sub(r"[^A-Za-z0-9._-]", "_", name).lstrip(".")
    return name[-120:] or "video.mp4"


class Storage:
    def __init__(self, root: Path) -> None:
        self.root = root

    def path(self, relative: str) -> Path:
        return self.root / relative

    @staticmethod
    def segment_video(segment_id: int, filename: str) -> str:
        return f"segments/{segment_id}/{safe_name(filename)}"

    @staticmethod
    def case_file(case_id: int, name: str) -> str:
        return f"cases/{case_id}/{name}"

    def save(self, source: BinaryIO, relative: str, max_bytes: int) -> int:
        """Copies ``source`` to ``relative`` in pieces, and returns its size. Over ``max_bytes``, or empty, nothing is kept."""
        path = self.path(relative)
        path.parent.mkdir(parents=True, exist_ok=True)
        written = 0
        try:
            with path.open("wb") as out:
                while chunk := source.read(CHUNK_BYTES):
                    written += len(chunk)
                    if written > max_bytes:
                        raise TooLarge(f"larger than {max_bytes} bytes")
                    out.write(chunk)
            if written == 0:
                raise EmptyUpload("no bytes")
        except BaseException:
            path.unlink(missing_ok=True)
            raise
        return written

    def delete_folder(self, relative: str) -> None:
        shutil.rmtree(self.path(relative), ignore_errors=True)
```

- [ ] **Step 4: Run the tests to see them pass**

Run: `scripts/server.sh sync && scripts/server.sh review-test -q`
Expected: `59 passed`

- [ ] **Step 5: Commit**

```bash
git add review/api/src/tvd_review/storage.py review/api/tests/test_storage.py
git commit -m "Keep the review app's videos and evidence under one folder"
```

---

### Task 4: The detection client

**Files:**
- Create: `review/api/src/tvd_review/detection/__init__.py`, `detection/client.py`, `detection/http.py`
- Create: `review/api/tests/fakes.py`
- Test: `review/api/tests/test_detection_http.py`

**Interfaces:**
- Produces, in `tvd_review.detection.client`: `ServiceCamera(camera_id, rules, motion, frame_size)` and `JobStatus(state, stage=None, frames_done=0, frames_total=0, failure=None)` (frozen dataclasses); the exceptions `DetectionError` (no answer or a server error: try again later), `Refused(reason)` (a 4xx: the service will not do it) and `JobGone` (a 404: the job or its file no longer exists); the abstract `DetectionClient` with `cameras() -> list[ServiceCamera]`, `submit(video: Path, camera_id: str, recorded_at: datetime) -> str` (the job id), `job(job_id) -> JobStatus`, `records(job_id) -> list[dict]`, `download(job_id, path, target: Path) -> None`, and `health() -> str` ("ok" or what is wrong).
- Produces: `HttpDetectionClient(base_url: str, transport: httpx2.BaseTransport | None = None, timeout: float = 30)`.
- Produces, for the tests: `fakes.CAMERA_KEY`, `fakes.FakeDetectionClient` (attributes `service_cameras`, `down`, `refusal`, `submitted`, `jobs`, `results`; methods `finish(job_id, records, files)` and `forget(job_id)`), and `fakes.make_record(job_id, track, ...) -> (record, files)`.

- [ ] **Step 1: Write the failing tests**

`review/api/tests/test_detection_http.py`:

```python
from datetime import datetime, timezone

import httpx2
import pytest

from tvd_review.detection.client import DetectionError, JobGone, JobStatus, Refused, ServiceCamera
from tvd_review.detection.http import HttpDetectionClient

T0 = datetime(2026, 11, 19, 7, 0, tzinfo=timezone.utc)


def client_answering(handler):
    return HttpDetectionClient("http://detection:8040", transport=httpx2.MockTransport(handler))


def no_answer(request):
    raise httpx2.ConnectError("connection refused", request=request)


@pytest.fixture
def video(tmp_path):
    path = tmp_path / "a.mp4"
    path.write_bytes(b"video bytes")
    return path


def test_cameras_are_read_from_the_service():
    def handler(request):
        assert request.url.path == "/cameras"
        camera = {"camera_id": "cam-a", "frame_size": [1280, 720], "motion": "fixed", "moving": False, "rules": ["red_light"]}
        return httpx2.Response(200, json=[camera])

    assert client_answering(handler).cameras() == [ServiceCamera("cam-a", ["red_light"], "fixed", (1280, 720))]


def test_submit_sends_the_video_and_its_fields_and_returns_the_job_id(video):
    seen = {}

    def handler(request):
        seen["path"], seen["body"] = request.url.path, request.read()
        return httpx2.Response(202, json={"job_id": "20261119-070000-abc123", "state": "queued"})

    assert client_answering(handler).submit(video, "cam-a", T0) == "20261119-070000-abc123"
    assert seen["path"] == "/jobs"
    for part in (b"video bytes", b"cam-a", b"2026-11-19T07:00:00+00:00"):
        assert part in seen["body"]


def test_a_refusal_carries_the_services_reason(video):
    def handler(request):
        return httpx2.Response(422, json={"detail": "The video is 1920x1080 but camera cam-a is 1280x720"})

    with pytest.raises(Refused, match="1920x1080"):
        client_answering(handler).submit(video, "cam-a", T0)


def test_a_server_error_or_no_answer_means_try_again_later(video):
    with pytest.raises(DetectionError):
        client_answering(lambda request: httpx2.Response(503, json={"detail": "queue full"})).submit(video, "cam-a", T0)
    with pytest.raises(DetectionError):
        client_answering(no_answer).cameras()


def test_the_state_of_a_job_is_read():
    def handler(request):
        assert request.url.path == "/jobs/j1"
        return httpx2.Response(
            200, json={"job_id": "j1", "state": "running", "stage": "tracking", "frames_done": 40, "frames_total": 100, "failure": None}
        )

    assert client_answering(handler).job("j1") == JobStatus("running", "tracking", 40, 100, None)


def test_a_job_the_service_no_longer_has_is_gone():
    with pytest.raises(JobGone):
        client_answering(lambda request: httpx2.Response(404, json={"detail": "No job j1"})).job("j1")


def test_records_and_files_are_fetched(tmp_path):
    def handler(request):
        if request.url.path == "/jobs/j1/records":
            return httpx2.Response(200, json={"schema_version": 2, "events": [{"event_id": "evt-1"}]})
        assert request.url.path == "/jobs/j1/files/clips/evt-1.mp4"
        return httpx2.Response(200, content=b"clip bytes")

    client = client_answering(handler)
    assert client.records("j1") == [{"event_id": "evt-1"}]
    client.download("j1", "clips/evt-1.mp4", tmp_path / "cases/1/clip.mp4")
    assert (tmp_path / "cases/1/clip.mp4").read_bytes() == b"clip bytes"


def test_a_missing_file_is_gone_and_leaves_nothing(tmp_path):
    with pytest.raises(JobGone):
        client_answering(lambda request: httpx2.Response(404, json={"detail": "No such file"})).download(
            "j1", "clips/x.mp4", tmp_path / "clip.mp4"
        )
    assert not (tmp_path / "clip.mp4").exists()


@pytest.mark.parametrize(
    "status, body, expected",
    [
        (200, {"status": "ok", "problems": []}, "ok"),
        (200, {"status": "degraded", "problems": ["the plate models run on the CPU"]}, "degraded: the plate models run on the CPU"),
        (503, {"status": "failing", "problems": ["no worker runs"]}, "failing: no worker runs"),
    ],
)
def test_health_reports_the_services_status(status, body, expected):
    assert client_answering(lambda request: httpx2.Response(status, json=body)).health() == expected


def test_health_says_when_the_service_does_not_answer():
    assert client_answering(no_answer).health() == "unreachable: ConnectError"
```

- [ ] **Step 2: Run them to see them fail**

Run: `scripts/server.sh sync && scripts/server.sh review-test tests/test_detection_http.py -q`
Expected: `ModuleNotFoundError: No module named 'tvd_review.detection'`

- [ ] **Step 3: Write the interface**

`review/api/src/tvd_review/detection/__init__.py`:

```python
"""How the app reaches the detection service: one interface, an HTTP and a recorded implementation (design, Section 5)."""

from tvd_review.detection.client import DetectionClient
from tvd_review.settings import Settings


def build_detection(settings: Settings) -> DetectionClient:
    """The client the settings name."""
    from tvd_review.detection.http import HttpDetectionClient

    return HttpDetectionClient(settings.detection_url)
```

`review/api/src/tvd_review/detection/client.py`:

```python
"""What the app asks of the detection service (src/tvd/service/api.py), whatever answers it."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class ServiceCamera:
    camera_id: str
    rules: list[str]
    motion: str  # fixed, or orb for a camera that moves
    frame_size: tuple[int, int]


@dataclass(frozen=True)
class JobStatus:
    state: str  # queued, running, done or failed
    stage: str | None = None
    frames_done: int = 0
    frames_total: int = 0
    failure: str | None = None


class DetectionError(Exception):
    """The service did not answer, or failed on its side: the same call may work later."""


class Refused(Exception):
    """The service refused the request (a 4xx), for a reason that will not change by waiting."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class JobGone(Exception):
    """The service does not have the job, or its file: it deletes job folders after 7 days."""


class DetectionClient(ABC):
    @abstractmethod
    def cameras(self) -> list[ServiceCamera]: ...

    @abstractmethod
    def submit(self, video: Path, camera_id: str, recorded_at: datetime) -> str:
        """Sends a video, and returns the job's id."""

    @abstractmethod
    def job(self, job_id: str) -> JobStatus: ...

    @abstractmethod
    def records(self, job_id: str) -> list[dict[str, Any]]:
        """The records of a finished job (schema version 2, docs/event_schema.md)."""

    @abstractmethod
    def download(self, job_id: str, path: str, target: Path) -> None:
        """Copies one file of the job's folder, by its path in the records, to ``target``."""

    def health(self) -> str:
        """"ok", or what is wrong, in a few words. This default asks for the cameras; a client that can ask more says more."""
        try:
            self.cameras()
        except DetectionError as error:
            return f"unreachable: {error}"
        return "ok"
```

- [ ] **Step 4: Write `review/api/src/tvd_review/detection/http.py`**

```python
"""The detection service over HTTP. Its answers become this package's values and exceptions: a refusal keeps the
service's reason, which the segment then shows."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx2

from tvd_review.detection.client import DetectionClient, DetectionError, JobGone, JobStatus, Refused, ServiceCamera

LONG_SECONDS = 600.0  # an upload or a download of a large video


class HttpDetectionClient(DetectionClient):
    def __init__(self, base_url: str, transport: httpx2.BaseTransport | None = None, timeout: float = 30) -> None:
        self.http = httpx2.Client(base_url=base_url, transport=transport, timeout=timeout)

    def cameras(self) -> list[ServiceCamera]:
        return [
            ServiceCamera(camera["camera_id"], list(camera["rules"]), camera["motion"], tuple(camera["frame_size"]))
            for camera in self._send("GET", "/cameras").json()
        ]

    def submit(self, video: Path, camera_id: str, recorded_at: datetime) -> str:
        with video.open("rb") as source:
            response = self._send(
                "POST", "/jobs", files={"video": (video.name, source, "video/mp4")},
                data={"camera_id": camera_id, "recorded_at": recorded_at.isoformat()}, timeout=LONG_SECONDS,
            )
        return response.json()["job_id"]

    def job(self, job_id: str) -> JobStatus:
        data = self._send("GET", f"/jobs/{job_id}").json()
        return JobStatus(data["state"], data.get("stage"), data.get("frames_done", 0), data.get("frames_total", 0), data.get("failure"))

    def records(self, job_id: str) -> list[dict[str, Any]]:
        return self._send("GET", f"/jobs/{job_id}/records").json()["events"]

    def download(self, job_id: str, path: str, target: Path) -> None:
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            with self.http.stream("GET", f"/jobs/{job_id}/files/{path}", timeout=LONG_SECONDS) as response:
                if response.status_code >= 400:
                    response.read()
                    self._check(response)
                with target.open("wb") as out:
                    for chunk in response.iter_bytes():
                        out.write(chunk)
        except httpx2.TransportError as error:
            target.unlink(missing_ok=True)
            raise DetectionError(type(error).__name__) from error
        except BaseException:
            target.unlink(missing_ok=True)
            raise

    def health(self) -> str:
        try:
            response = self.http.get("/health")
        except httpx2.TransportError as error:
            return f"unreachable: {type(error).__name__}"
        try:
            data = response.json()
        except ValueError:
            return f"HTTP {response.status_code}"
        if data.get("status") == "ok":
            return "ok"
        problems = "; ".join(str(problem) for problem in data.get("problems", []))
        status = data.get("status") or f"HTTP {response.status_code}"
        return f"{status}: {problems}" if problems else str(status)

    def _send(self, method: str, path: str, **options: Any) -> httpx2.Response:
        try:
            response = self.http.request(method, path, **options)
        except httpx2.TransportError as error:
            raise DetectionError(type(error).__name__) from error
        self._check(response)
        return response

    @staticmethod
    def _check(response: httpx2.Response) -> None:
        if response.status_code < 400:
            return
        try:
            detail = response.json().get("detail", "")
        except ValueError:
            detail = response.text
        if not isinstance(detail, str):
            detail = json.dumps(detail, ensure_ascii=False)
        if response.status_code == 404:
            raise JobGone(detail or "not found")
        if response.status_code >= 500:
            raise DetectionError(f"HTTP {response.status_code}: {detail}")
        raise Refused(detail or f"HTTP {response.status_code}")
```

- [ ] **Step 5: Write the test doubles, `review/api/tests/fakes.py`**

The later tasks use them; nothing tests them directly.

```python
"""Test doubles of the detection service, and records shaped as it writes them. Plates are fake (TEST...)."""

from __future__ import annotations

import copy
from datetime import datetime
from pathlib import Path
from typing import Any

from tvd_review.detection.client import DetectionClient, DetectionError, JobGone, JobStatus, Refused, ServiceCamera

CAMERA_KEY = "khoa-thiet-bi-thu-nghiem"  # the test settings' camera key


class FakeDetectionClient(DetectionClient):
    """The detection service in memory. Jobs move only when a test says so; ``down`` makes every call fail as if the
    service were off; ``refusal`` makes it refuse every video with that reason."""

    def __init__(self) -> None:
        self.service_cameras = [ServiceCamera("cam-a", ["red_light"], "fixed", (1280, 720))]
        self.down = False
        self.refusal: str | None = None
        self.submitted: list[dict[str, Any]] = []
        self.jobs: dict[str, JobStatus] = {}
        self.results: dict[str, tuple[list[dict[str, Any]], dict[str, bytes]]] = {}

    def _answer(self) -> None:
        if self.down:
            raise DetectionError("ConnectError")

    def cameras(self) -> list[ServiceCamera]:
        self._answer()
        return list(self.service_cameras)

    def submit(self, video: Path, camera_id: str, recorded_at: datetime) -> str:
        self._answer()
        if self.refusal:
            raise Refused(self.refusal)
        job_id = f"job{len(self.submitted) + 1}"
        self.submitted.append({"job_id": job_id, "video": video.read_bytes(), "camera_id": camera_id, "recorded_at": recorded_at})
        self.jobs[job_id] = JobStatus("queued")
        return job_id

    def job(self, job_id: str) -> JobStatus:
        self._answer()
        if job_id not in self.jobs:
            raise JobGone(f"No job {job_id}")
        return self.jobs[job_id]

    def finish(self, job_id: str, records: list[dict[str, Any]], files: dict[str, bytes]) -> None:
        self.jobs[job_id] = JobStatus("done", None, 100, 100)
        self.results[job_id] = (records, files)

    def forget(self, job_id: str) -> None:
        """What the service does with a job after 7 days."""
        self.jobs.pop(job_id, None)
        self.results.pop(job_id, None)

    def records(self, job_id: str) -> list[dict[str, Any]]:
        self._answer()
        if job_id not in self.results:
            raise JobGone(f"No job {job_id}")
        return copy.deepcopy(self.results[job_id][0])

    def download(self, job_id: str, path: str, target: Path) -> None:
        self._answer()
        files = self.results.get(job_id, ([], {}))[1]
        if path not in files:
            raise JobGone(f"No file {path}")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(files[path])


def make_record(
    job_id: str, track: int, *, rule: str = "red_light", vehicle: str = "car", plate: str | None = "TEST1234",
    status: str = "read", roles: tuple[str, ...] = ("before", "entry", "after"), flags: list[str] | None = None,
) -> tuple[dict[str, Any], dict[str, bytes]]:
    """A record of schema version 2 as the service writes it (docs/event_schema.md), and the files it names."""
    name = f"evt-{job_id}-{rule}-f00100-t{track}"
    frames = [
        {"role": role, "frame_in_clip": index, "source_frame": 100 + index, "image": f"evidence/{name}_{role}.jpg"}
        for index, role in enumerate(roles)
    ]
    plate_path = f"plates/{name}_f00100.png" if plate else None
    record = {
        "schema_version": 2,
        "event_id": name,
        "camera_id": "cam-a",
        "video": {"video_id": job_id, "fps": 25, "width": 1280, "height": 720, "recorded_at": "2026-11-19T07:00:00+00:00"},
        "violation_type": rule,
        "track": {"tracking_session": f"{job_id}/ocsort", "track_id": track, "class_name": vehicle},
        "time": {"start_at": "2026-11-19T07:00:03+00:00", "trigger_at": "2026-11-19T07:00:05+00:00", "end_at": "2026-11-19T07:00:07+00:00"},
        "why": "Crossed the stop line while the signal was red",
        "signal_source": "camera" if rule == "red_light" else None,
        "evidence": {"clip": f"clips/{name}.mp4", "clip_frames": [50, 150], "plate_crop": plate_path, "frames": frames},
        "license_plate": {"status": status, "text": plate, "agreement": 0.9 if plate else None},
        "needs_attention": flags or [],
        "review": {"status": "pending"},
    }
    files = {f"clips/{name}.mp4": f"clip {name}".encode()}
    files.update({frame["image"]: f"image {frame['role']}".encode() for frame in frames})
    if plate_path:
        files[plate_path] = b"plate image"
    return record, files
```

- [ ] **Step 6: Run the tests to see them pass**

Run: `scripts/server.sh sync && scripts/server.sh review-test -q`
Expected: `71 passed`

- [ ] **Step 7: Commit**

```bash
git add review/api/src/tvd_review/detection review/api/tests/fakes.py review/api/tests/test_detection_http.py
git commit -m "Reach the detection service through a client interface, over HTTP"
```

---

### Task 5: The app's cameras

**Files:**
- Create: `review/config/cameras.yaml`
- Create: `review/api/src/tvd_review/cameras/loader.py`, `cameras/schemas.py`, `cameras/routes.py`
- Modify: `review/api/src/tvd_review/app.py`, `review/api/src/tvd_review/cli.py`
- Modify: `review/api/tests/conftest.py`, `review/api/tests/test_access.py`
- Test: `review/api/tests/test_cameras.py`

**Interfaces:**
- Consumes: `Camera` (Task 2), `DetectionClient`, `DetectionError`, `ServiceCamera`, `build_detection` (Task 4), `Storage` (Task 3).
- Produces: `create_app(settings, hasher=None, clock=utc_now, detection: DetectionClient | None = None)`, with `app.state.detection` and `app.state.storage`; `CameraEntry`, `CamerasFile`, `load_cameras(db, entries) -> list[str]`; `CameraOut`; `GET /api/cameras`; the command `python -m tvd_review.cli load-cameras <file>`; the fixtures `detection` (a `FakeDetectionClient`) and `camera` (`cam-a`, "Camera A", "Ngã tư thử nghiệm").

- [ ] **Step 1: Give the tests a storage folder, a camera key, the fake client and a camera**

In `review/api/tests/conftest.py`, add after the other imports:

```python
from fakes import CAMERA_KEY, FakeDetectionClient
from tvd_review.cameras.models import Camera
```

Replace the `settings` fixture with:

```python
@pytest.fixture
def settings(database_url: str, engine: Engine, tmp_path: Path) -> Iterator[Settings]:
    """The settings of a test API, on the test database, with its own storage folder. After the test, every table is emptied."""
    yield Settings(database_url=database_url, storage_dir=tmp_path / "storage", camera_key=CAMERA_KEY, _env_file=None)
    tables = ", ".join(table.fullname for table in Base.metadata.sorted_tables)
    with engine.begin() as connection:
        connection.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
```

Replace the `app` fixture with:

```python
@pytest.fixture
def app(settings: Settings, hasher: PasswordHasher, clock: FakeClock, detection: FakeDetectionClient) -> FastAPI:
    return create_app(settings, hasher=hasher, clock=clock, detection=detection)
```

and append:

```python
@pytest.fixture
def detection() -> FakeDetectionClient:
    return FakeDetectionClient()


@pytest.fixture
def camera(db: Session) -> Camera:
    """The camera the fake detection service has."""
    camera = Camera(camera_id="cam-a", name="Camera A", location="Ngã tư thử nghiệm", active=True)
    db.add(camera)
    db.commit()
    return camera
```

- [ ] **Step 2: Write the failing tests**

`review/api/tests/test_cameras.py`:

```python
from pathlib import Path

import yaml

from tvd_review.cameras.loader import CameraEntry, CamerasFile, load_cameras
from tvd_review.cameras.models import Camera
from tvd_review.cli import main

CAMERAS = """\
cameras:
  - camera_id: cam-a
    name: Camera A
    location: Ngã tư A
  - camera_id: cam-b
    name: Camera B
    location: Ngã tư B
"""


def entry(camera_id, name):
    return CameraEntry(camera_id=camera_id, name=name, location=f"Ngã tư {name}")


def test_load_cameras_adds_updates_and_deactivates(db):
    assert load_cameras(db, [entry("cam-a", "A"), entry("cam-old", "Old")]) == ["added cam-a", "added cam-old"]
    assert load_cameras(db, [entry("cam-a", "Camera A")]) == ["updated cam-a", "deactivated cam-old"]
    db.expire_all()
    assert db.get(Camera, "cam-a").name == "Camera A"
    assert db.get(Camera, "cam-old").active is False


def test_the_load_cameras_command_reads_a_yaml_file(settings, monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("REVIEW_DATABASE_URL", settings.database_url)
    path = tmp_path / "cameras.yaml"
    path.write_text(CAMERAS, encoding="utf-8")
    assert main(["load-cameras", str(path)]) == 0
    assert capsys.readouterr().out.splitlines() == ["added cam-a", "added cam-b"]


def test_the_projects_cameras_file_names_the_services_cameras():
    path = Path(__file__).resolve().parents[2] / "config" / "cameras.yaml"
    cameras = CamerasFile.model_validate(yaml.safe_load(path.read_text(encoding="utf-8"))).cameras
    assert {camera.camera_id for camera in cameras} == {"rlr_occasions-C", "traffic_video_modified", "video-test"}


def test_cameras_show_what_the_detection_service_knows(client, make_account, log_in, camera, db):
    db.add(Camera(camera_id="cam-z", name="Camera Z", location="Ngã tư Z", active=True))
    db.commit()
    make_account(username="canbo")
    log_in("canbo")
    assert client.get("/api/cameras").json() == [
        {
            "camera_id": "cam-a", "name": "Camera A", "location": "Ngã tư thử nghiệm", "active": True,
            "in_detection": True, "rules": ["red_light"], "motion": "fixed", "frame_size": [1280, 720],
        },
        {
            "camera_id": "cam-z", "name": "Camera Z", "location": "Ngã tư Z", "active": True,
            "in_detection": False, "rules": [], "motion": None, "frame_size": None,
        },
    ]


def test_cameras_are_listed_while_the_detection_service_is_down(client, make_account, log_in, camera, detection):
    detection.down = True
    make_account(username="canbo")
    log_in("canbo")
    assert [camera["in_detection"] for camera in client.get("/api/cameras").json()] == [False]
```

- [ ] **Step 3: Run them to see them fail**

Run: `scripts/server.sh sync && scripts/server.sh review-test tests/test_cameras.py -q`
Expected: `ModuleNotFoundError: No module named 'tvd_review.cameras.loader'`

- [ ] **Step 4: Write the cameras file, `review/config/cameras.yaml`**

```yaml
# The review app's cameras: the same ids as the detection service's camera files (configs/cameras/), with the name
# the interface shows and the location printed on decisions. The locations are fictitious.
# Load it with: python -m tvd_review.cli load-cameras review/config/cameras.yaml
cameras:
  - camera_id: rlr_occasions-C
    name: Camera C – Ngã tư Hoà Bình
    location: Ngã tư Hoà Bình – Lê Lợi, phường Trung Tâm, Thành phố Demo
  - camera_id: traffic_video_modified
    name: Camera nút giao Trần Phú
    location: Nút giao Trần Phú – Nguyễn Trãi, phường Hải Châu Mới, Thành phố Demo
  - camera_id: video-test
    name: Camera đường Võ Văn Kiệt
    location: Đường Võ Văn Kiệt, đoạn qua cầu Số 3, Thành phố Demo
```

- [ ] **Step 5: Write `review/api/src/tvd_review/cameras/loader.py`**

```python
"""The cameras table, made to match a YAML file (review/config/cameras.yaml)."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from tvd_review.cameras.models import Camera


class CameraEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    camera_id: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=128)
    location: str = Field(min_length=1, max_length=256)


class CamerasFile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cameras: list[CameraEntry]


def load_cameras(db: Session, entries: list[CameraEntry]) -> list[str]:
    """New cameras are added and known ones updated. A camera missing from the file is deactivated, never deleted:
    its segments still name it. One report line per change."""
    lines = []
    for entry in entries:
        camera = db.get(Camera, entry.camera_id)
        if camera is None:
            db.add(Camera(camera_id=entry.camera_id, name=entry.name, location=entry.location, active=True))
            lines.append(f"added {entry.camera_id}")
        else:
            camera.name, camera.location, camera.active = entry.name, entry.location, True
            lines.append(f"updated {entry.camera_id}")
    listed = {entry.camera_id for entry in entries}
    missing = select(Camera).where(Camera.camera_id.not_in(sorted(listed)), Camera.active).order_by(Camera.camera_id)
    for camera in db.scalars(missing):
        camera.active = False
        lines.append(f"deactivated {camera.camera_id}")
    db.commit()
    return lines
```

- [ ] **Step 6: Write the camera route**

`review/api/src/tvd_review/cameras/schemas.py`:

```python
"""The camera body, as the contract names it."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


class CameraOut(BaseModel):
    camera_id: str
    name: str
    location: str
    active: bool
    in_detection: bool  # whether the detection service has the camera now
    rules: list[Literal["red_light", "wrong_way"]]  # empty when the service does not have it
    motion: Literal["fixed", "orb"] | None
    frame_size: list[int] | None  # [width, height]
```

`review/api/src/tvd_review/cameras/routes.py`:

```python
"""GET /api/cameras: the app's cameras, with what the detection service knows of each."""

from __future__ import annotations

from fastapi import APIRouter, Request
from sqlalchemy import select

from tvd_review.cameras.models import Camera
from tvd_review.cameras.schemas import CameraOut
from tvd_review.dependencies import CurrentUser, Db
from tvd_review.detection.client import DetectionError, ServiceCamera
from tvd_review.schemas import ErrorMessage

router = APIRouter(tags=["cameras"])


def describe(camera: Camera, service: ServiceCamera | None) -> CameraOut:
    return CameraOut(
        camera_id=camera.camera_id, name=camera.name, location=camera.location, active=camera.active,
        in_detection=service is not None, rules=service.rules if service else [],
        motion=service.motion if service else None, frame_size=list(service.frame_size) if service else None,
    )


@router.get("/api/cameras", response_model=list[CameraOut], responses={401: {"model": ErrorMessage}})
def list_cameras(request: Request, db: Db, user: CurrentUser) -> list[CameraOut]:
    """When the detection service does not answer, every camera is listed as not in it."""
    try:
        known = {camera.camera_id: camera for camera in request.app.state.detection.cameras()}
    except DetectionError:
        known = {}
    cameras = db.scalars(select(Camera).order_by(Camera.camera_id)).all()
    return [describe(camera, known.get(camera.camera_id)) for camera in cameras]
```

- [ ] **Step 7: Give the app its detection client, storage and camera route**

`review/api/src/tvd_review/app.py` becomes:

```python
"""The FastAPI app. Everything a route needs is in ``app.state``, made here once, so that tests can replace it."""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import FastAPI

from tvd_review.accounts.passwords import Argon2PasswordHasher, PasswordHasher
from tvd_review.accounts.routes import router as accounts_router
from tvd_review.accounts.sessions import utc_now
from tvd_review.cameras.routes import router as cameras_router
from tvd_review.db import make_engine, make_session_factory
from tvd_review.detection import build_detection
from tvd_review.detection.client import DetectionClient
from tvd_review.health import DatabaseCheck
from tvd_review.health import router as health_router
from tvd_review.settings import Settings
from tvd_review.storage import Storage


def create_app(
    settings: Settings, hasher: PasswordHasher | None = None, clock: Callable[[], datetime] = utc_now,
    detection: DetectionClient | None = None,
) -> FastAPI:
    engine = make_engine(settings.database_url)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        yield
        engine.dispose()

    # The docs live under /api, the only path nginx sends to the API (Part 10).
    app = FastAPI(
        title="TVD review API", version="1", lifespan=lifespan,
        docs_url="/api/docs", redoc_url=None, openapi_url="/api/openapi.json",
    )
    app.state.settings = settings
    app.state.engine = engine
    app.state.sessions = make_session_factory(engine)
    app.state.hasher = hasher or Argon2PasswordHasher()
    app.state.clock = clock
    app.state.detection = detection or build_detection(settings)
    app.state.storage = Storage(settings.storage_dir)
    app.state.checks = [DatabaseCheck(engine)]
    app.include_router(accounts_router)
    app.include_router(health_router)
    app.include_router(cameras_router)
    return app
```

- [ ] **Step 8: Add the `load-cameras` command**

`review/api/src/tvd_review/cli.py` becomes (the accounts part is unchanged; reading a file and opening the database are shared now):

```python
"""The API's commands. The database is REVIEW_DATABASE_URL's.

    python -m tvd_review.cli create-accounts review/local/accounts.yaml   (the shape: review/config/accounts.example.yaml)
    python -m tvd_review.cli load-cameras review/config/cameras.yaml
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable
from pathlib import Path
from typing import TypeVar

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy.orm import Session

from tvd_review.accounts.models import Role
from tvd_review.accounts.passwords import Argon2PasswordHasher, PasswordHasher
from tvd_review.accounts.service import create_account, find_account
from tvd_review.cameras.loader import CamerasFile, load_cameras
from tvd_review.db import make_engine, make_session_factory
from tvd_review.settings import Settings

Model = TypeVar("Model", bound=BaseModel)


class AccountEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=8, max_length=256)
    full_name: str = Field(min_length=1, max_length=128)
    title: str = Field(min_length=1, max_length=128)
    unit: str = Field(min_length=1, max_length=256)
    role: Role


class AccountsFile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    accounts: list[AccountEntry]


def create_accounts(db: Session, hasher: PasswordHasher, entries: list[AccountEntry]) -> list[str]:
    """Creates each account whose username is new; an existing one is left as it is. One report line per entry."""
    lines = []
    for entry in entries:
        if find_account(db, entry.username) is not None:
            lines.append(f"skipped {entry.username}: already exists")
            continue
        create_account(
            db, hasher, username=entry.username, password=entry.password, full_name=entry.full_name,
            title=entry.title, unit=entry.unit, role=entry.role,
        )
        lines.append(f"created {entry.username} ({entry.role.value})")
    db.commit()
    return lines


def read_file(path: Path, model: type[Model]) -> Model | None:
    """The YAML file, checked; None, with the reason on stderr, if it cannot be used."""
    try:
        return model.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
    except (OSError, yaml.YAMLError, ValidationError) as error:
        print(f"{path}: {error}", file=sys.stderr)
        return None


def with_database(run: Callable[[Session], list[str]]) -> int:
    engine = make_engine(Settings().database_url)
    try:
        with make_session_factory(engine)() as db:
            for line in run(db):
                print(line)
    finally:
        engine.dispose()
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m tvd_review.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    accounts = commands.add_parser("create-accounts", help="create the accounts of a YAML file; existing usernames are skipped")
    accounts.add_argument("file", type=Path)
    cameras = commands.add_parser("load-cameras", help="make the cameras table match a YAML file")
    cameras.add_argument("file", type=Path)
    args = parser.parse_args(argv)

    if args.command == "create-accounts":
        accounts_file = read_file(args.file, AccountsFile)
        if accounts_file is None:
            return 2
        return with_database(lambda db: create_accounts(db, Argon2PasswordHasher(), accounts_file.accounts))
    cameras_file = read_file(args.file, CamerasFile)
    if cameras_file is None:
        return 2
    return with_database(lambda db: load_cameras(db, cameras_file.cameras))


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 9: Give the route its access rule**

In `review/api/tests/test_access.py`, add to `ACCESS`:

```python
    ("GET", "/api/cameras"): "logged_in",
```

- [ ] **Step 10: Run the tests to see them pass**

Run: `scripts/server.sh sync && scripts/server.sh review-test -q`
Expected: `76 passed`. The Part 6 tests of the CLI still pass: `create-accounts` prints the same lines.

- [ ] **Step 11: Commit**

```bash
git add review/config/cameras.yaml review/api/src/tvd_review/cameras review/api/src/tvd_review/app.py \
    review/api/src/tvd_review/cli.py review/api/tests/conftest.py review/api/tests/test_access.py review/api/tests/test_cameras.py
git commit -m "List the review app's cameras with what the detection service knows of them"
```

---

### Task 6: Receiving a segment

**Files:**
- Modify: `review/api/src/tvd_review/accounts/schemas.py`, `review/api/src/tvd_review/dependencies.py`, `review/api/src/tvd_review/app.py`
- Create: `review/api/src/tvd_review/segments/schemas.py`, `segments/routes.py`
- Modify: `review/api/tests/test_access.py`
- Test: `review/api/tests/test_upload.py`

**Interfaces:**
- Consumes: `Segment` (Task 2), `Storage`, `TooLarge`, `EmptyUpload` (Task 3), `DetectionError` (Task 4), `Camera` (Task 2).
- Produces: `AccountRef(id, full_name)`; `authority_or_device(request, db) -> User | None` and `AuthorityOrDevice` (None for a device); `SegmentOut` with `SegmentOut.of(segment)`; `POST /api/segments` (202); the app's middleware refusing an upload announced larger than `max_upload_mb`.

- [ ] **Step 1: Write the failing tests**

`review/api/tests/test_upload.py`:

```python
from datetime import datetime, timezone

from fastapi.testclient import TestClient

from fakes import CAMERA_KEY
from tvd_review.accounts.models import Role
from tvd_review.app import create_app

RECORDED_AT = "2026-11-19T14:30:00+07:00"


def upload(client, camera_id="cam-a", recorded_at=RECORDED_AT, content=b"video bytes", filename="cam-a.mp4", headers=None):
    return client.post(
        "/api/segments", files={"video": (filename, content, "video/mp4")},
        data={"camera_id": camera_id, "recorded_at": recorded_at}, headers=headers or {},
    )


def as_authority(make_account, log_in):
    make_account(Role.AUTHORITY, username="truongphong")
    log_in("truongphong")


def test_the_authority_uploads_a_segment_that_waits_for_the_worker(client, make_account, log_in, camera, settings):
    as_authority(make_account, log_in)
    response = upload(client)
    assert response.status_code == 202
    body = response.json()
    assert (body["state"], body["camera_name"], body["submitted_via"]) == ("received", "Camera A", "web")
    assert body["submitted_by"]["full_name"] == "Nguyễn Văn Thử"
    assert body["size_bytes"] == len(b"video bytes")
    assert datetime.fromisoformat(body["recorded_at"]) == datetime(2026, 11, 19, 7, 30, tzinfo=timezone.utc)
    assert (settings.storage_dir / f"segments/{body['id']}/cam-a.mp4").read_bytes() == b"video bytes"


def test_a_device_uploads_with_the_camera_key(client, camera):
    response = upload(client, headers={"X-Camera-Key": CAMERA_KEY})
    assert response.status_code == 202
    assert (response.json()["submitted_via"], response.json()["submitted_by"]) == ("device", None)


def test_a_wrong_camera_key_is_refused(client, camera):
    assert upload(client, headers={"X-Camera-Key": "khoa-sai-khoa-sai-khoa-sai"}).status_code == 401


def test_devices_are_refused_when_no_key_is_set(app, client, camera):
    app.state.settings = app.state.settings.model_copy(update={"camera_key": None})
    assert upload(client, headers={"X-Camera-Key": CAMERA_KEY}).status_code == 401


def test_an_unknown_camera_is_refused(client, make_account, log_in, camera):
    as_authority(make_account, log_in)
    response = upload(client, camera_id="cam-x")
    assert response.status_code == 422
    assert "cam-x" in response.json()["detail"]


def test_a_camera_the_detection_service_lacks_is_refused(client, make_account, log_in, camera, detection):
    detection.service_cameras = []
    as_authority(make_account, log_in)
    assert upload(client).status_code == 422


def test_a_segment_is_accepted_while_the_detection_service_is_down(client, make_account, log_in, camera, detection):
    detection.down = True
    as_authority(make_account, log_in)
    assert upload(client).status_code == 202


def test_a_time_without_its_zone_is_refused(client, make_account, log_in, camera):
    as_authority(make_account, log_in)
    response = upload(client, recorded_at="2026-11-19T14:30:00")
    assert response.status_code == 422
    assert "time zone" in response.json()["detail"]


def test_an_empty_upload_is_refused(client, make_account, log_in, camera):
    as_authority(make_account, log_in)
    response = upload(client, content=b"")
    assert response.status_code == 422
    assert "empty" in response.json()["detail"]


def test_an_upload_announced_over_the_limit_is_refused_before_it_is_read(settings, hasher, clock, detection, camera):
    small = settings.model_copy(update={"max_upload_mb": 1})
    with TestClient(create_app(small, hasher=hasher, clock=clock, detection=detection)) as client:
        response = upload(client, content=b"x" * (2 * 2**20), headers={"X-Camera-Key": CAMERA_KEY})
    assert response.status_code == 413


def test_a_file_name_with_folders_stays_in_the_segment_folder(client, camera, settings):
    response = upload(client, filename="../../evil.mp4", headers={"X-Camera-Key": CAMERA_KEY})
    assert response.status_code == 202
    assert (settings.storage_dir / f"segments/{response.json()['id']}/evil.mp4").is_file()
    assert not (settings.storage_dir.parent / "evil.mp4").exists()
```

- [ ] **Step 2: Run them to see them fail**

Run: `scripts/server.sh sync && scripts/server.sh review-test tests/test_upload.py -q`
Expected: `11 failed`, each with `404` where `202`, `401` or `422` was expected: the route does not exist yet.

- [ ] **Step 3: Add `AccountRef`**

Append to `review/api/src/tvd_review/accounts/schemas.py`:

```python
class AccountRef(BaseModel):
    """Who did something, as other bodies name an account."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
```

- [ ] **Step 4: Add the authority-or-device check**

In `review/api/src/tvd_review/dependencies.py`, add `import hmac` after `from __future__ import annotations`, and append:

```python
def authority_or_device(request: Request, db: Db) -> User | None:
    """POST /api/segments (design, Section 6.1): a device with the camera key (None), or the authority, logged in.
    A key that is sent but wrong is refused, even with a session: a device never has one."""
    key = request.headers.get("X-Camera-Key")
    if key is not None:
        expected = request.app.state.settings.camera_key
        if expected is None or not hmac.compare_digest(key.encode(), expected.encode()):
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong camera key")
        return None
    user = current_user(request, db)
    if user.role != Role.AUTHORITY:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Your role may not do this")
    return user


AuthorityOrDevice = Annotated[User | None, Depends(authority_or_device)]
```

- [ ] **Step 5: Write the segment body, `review/api/src/tvd_review/segments/schemas.py`**

```python
"""The bodies of the segment routes, as the contract names them."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from tvd_review.accounts.schemas import AccountRef
from tvd_review.segments.models import Segment

SegmentState = Literal["received", "queued", "processing", "importing", "done", "failed"]


class SegmentOut(BaseModel):
    id: int
    camera_id: str
    camera_name: str
    recorded_at: datetime
    original_filename: str
    size_bytes: int
    submitted_via: Literal["web", "device"]
    submitted_by: AccountRef | None
    state: SegmentState
    stage: str | None
    progress: float | None  # frames done over frames in the video, while processing
    failure: str | None
    case_count: int
    created_at: datetime
    finished_at: datetime | None

    @classmethod
    def of(cls, segment: Segment) -> SegmentOut:
        processing = segment.state == "processing"
        return cls(
            id=segment.id, camera_id=segment.camera_id, camera_name=segment.camera.name, recorded_at=segment.recorded_at,
            original_filename=segment.original_filename, size_bytes=segment.size_bytes, submitted_via=segment.submitted_via,
            submitted_by=AccountRef.model_validate(segment.submitter) if segment.submitter else None,
            state=segment.state, stage=segment.stage if processing else None,
            progress=min(segment.frames_done / segment.frames_total, 1.0) if processing and segment.frames_total else None,
            failure=segment.failure, case_count=segment.case_count, created_at=segment.created_at,
            finished_at=segment.finished_at,
        )
```

- [ ] **Step 6: Write the upload route, `review/api/src/tvd_review/segments/routes.py`**

```python
"""POST /api/segments, and the segment pages (Task 7)."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile, status

from tvd_review.cameras.models import Camera
from tvd_review.dependencies import AuthorityOrDevice, Db
from tvd_review.detection.client import DetectionClient, DetectionError
from tvd_review.schemas import ErrorMessage
from tvd_review.segments.models import Segment
from tvd_review.segments.schemas import SegmentOut
from tvd_review.storage import EmptyUpload, TooLarge

router = APIRouter(tags=["segments"])


def errors(*codes: int) -> dict[int | str, dict[str, object]]:
    return {code: {"model": ErrorMessage} for code in codes}


def detection_has(detection: DetectionClient, camera_id: str) -> bool:
    """Whether the detection service has the camera. When it does not answer, the segment is accepted and waits
    (design, Section 6.1); the service checks the camera itself when the worker sends it."""
    try:
        return any(camera.camera_id == camera_id for camera in detection.cameras())
    except DetectionError:
        return True


@router.post("/api/segments", status_code=status.HTTP_202_ACCEPTED, response_model=SegmentOut, responses=errors(401, 403, 413, 422))
def upload_segment(
    request: Request, db: Db, submitter: AuthorityOrDevice, video: Annotated[UploadFile, File()],
    camera_id: Annotated[str, Form()], recorded_at: Annotated[datetime, Form()],
) -> SegmentOut:
    """Stores the video and answers at once: the worker sends it to the detection service."""
    state = request.app.state
    if recorded_at.tzinfo is None:
        raise HTTPException(422, "recorded_at needs its time zone, e.g. 2026-11-19T14:30:00+07:00")
    camera = db.get(Camera, camera_id)
    if camera is None or not camera.active:
        raise HTTPException(422, f"No active camera {camera_id!r} in the app")
    if not detection_has(state.detection, camera_id):
        raise HTTPException(422, f"The detection service has no camera {camera_id!r}")
    segment = Segment(
        camera_id=camera_id, recorded_at=recorded_at, original_filename=(video.filename or "video.mp4")[:255],
        submitted_via="web" if submitter else "device", submitted_by=submitter.id if submitter else None,
        state="received", created_at=state.clock(),
    )
    db.add(segment)
    db.flush()  # gives the segment its id, which names its folder
    relative = state.storage.segment_video(segment.id, segment.original_filename)
    try:
        segment.size_bytes = state.storage.save(video.file, relative, state.settings.max_upload_mb * 2**20)
    except (TooLarge, EmptyUpload) as error:
        state.storage.delete_folder(f"segments/{segment.id}")
        db.rollback()
        if isinstance(error, TooLarge):
            raise HTTPException(413, f"The upload is larger than {state.settings.max_upload_mb} MB") from None
        raise HTTPException(422, "The upload is empty") from None
    segment.video_path = relative
    db.commit()
    return SegmentOut.of(segment)
```

- [ ] **Step 7: Refuse an upload announced too large, and add the router**

In `review/api/src/tvd_review/app.py`, the FastAPI imports become:

```python
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
```

add after the other router import:

```python
from tvd_review.segments.routes import router as segments_router
```

and before `return app`:

```python
    app.include_router(segments_router)
    limit = settings.max_upload_mb * 2**20

    @app.middleware("http")
    async def refuse_large_uploads(request: Request, call_next):
        """A segment announced larger than the limit is refused before it is read; one without a length, while it is saved."""
        length = request.headers.get("content-length", "")
        if request.method == "POST" and request.url.path == "/api/segments" and length.isdigit() and int(length) > limit:
            return JSONResponse(status_code=413, content={"detail": f"The upload is larger than {settings.max_upload_mb} MB"})
        return await call_next(request)
```

- [ ] **Step 8: Give the route its access rule**

In `review/api/tests/test_access.py`, add to `ACCESS`:

```python
    ("POST", "/api/segments"): "authority_or_device",
```

- [ ] **Step 9: Run the tests to see them pass**

Run: `scripts/server.sh sync && scripts/server.sh review-test -q`
Expected: `87 passed`. `test_access.py` now checks that an officer gets `403` and a caller without a session `401`, and `test_contract.py` that the body is the contract's `Segment`.

- [ ] **Step 10: Commit**

```bash
git add review/api/src/tvd_review/accounts/schemas.py review/api/src/tvd_review/dependencies.py review/api/src/tvd_review/app.py \
    review/api/src/tvd_review/segments review/api/tests/test_access.py review/api/tests/test_upload.py
git commit -m "Receive camera segments from the authority or from a device with the camera key"
```

---

### Task 7: The segment pages

**Files:**
- Create: `review/api/src/tvd_review/cases/schemas.py`
- Modify: `review/api/src/tvd_review/segments/schemas.py`, `review/api/src/tvd_review/segments/routes.py`
- Modify: `review/api/tests/test_access.py`
- Test: `review/api/tests/test_segments.py`

**Interfaces:**
- Consumes: `Case` (Task 2), `SegmentOut` (Task 6).
- Produces: `CaseSummary` with `CaseSummary.of(case)`; `file_url(case_id, name) -> str`; `thumbnail_url(case) -> str | None`; `SegmentDetail`, `SegmentPage`; `GET /api/segments`, `GET /api/segments/{segment_id}`, `GET /api/segments/{segment_id}/video`. A case's `evidence` holds `{"clip": name | None, "frames": [{"role", "file"}], "plate": name | None}` (Task 9 writes it).

- [ ] **Step 1: Write the failing tests**

`review/api/tests/test_segments.py`:

```python
from datetime import datetime, timedelta, timezone

import pytest

from tvd_review.cases.models import Case
from tvd_review.segments.models import Segment

T0 = datetime(2026, 11, 19, 7, 0, tzinfo=timezone.utc)


def add_segment(db, minutes, **fields):
    segment = Segment(
        camera_id="cam-a", recorded_at=T0, original_filename=f"s{minutes}.mp4", submitted_via="device",
        created_at=T0 + timedelta(minutes=minutes), **fields,
    )
    db.add(segment)
    db.commit()
    return segment


@pytest.fixture
def officer(make_account, log_in):
    make_account(username="canbo")
    log_in("canbo")


def test_segments_are_listed_newest_first(client, officer, camera, db):
    for minutes in (1, 3, 2):
        add_segment(db, minutes)
    body = client.get("/api/segments").json()
    assert [segment["original_filename"] for segment in body["items"]] == ["s3.mp4", "s2.mp4", "s1.mp4"]
    assert (body["total"], body["items"][0]["camera_name"]) == (3, "Camera A")


def test_segments_are_filtered_by_state_and_paged(client, officer, camera, db):
    for minutes in range(5):
        add_segment(db, minutes, state="done" if minutes % 2 else "received")
    body = client.get("/api/segments", params={"state": "received", "page": 2, "page_size": 2}).json()
    assert (body["total"], body["page"], body["page_size"]) == (3, 2, 2)
    assert [segment["original_filename"] for segment in body["items"]] == ["s0.mp4"]


def test_a_processing_segment_shows_its_stage_and_progress(client, officer, camera, db):
    add_segment(db, 1, state="processing", stage="tracking", frames_done=30, frames_total=120)
    segment = client.get("/api/segments").json()["items"][0]
    assert (segment["state"], segment["stage"], segment["progress"]) == ("processing", "tracking", 0.25)


def test_a_segment_page_lists_its_cases_with_their_thumbnails(client, officer, camera, db):
    segment = add_segment(db, 1, state="done", case_count=1)
    case = Case(
        segment_id=segment.id, event_id="evt-1", violation_type="red_light", vehicle_class="car", trigger_at=T0,
        why="Crossed the stop line", ocr_status="uncertain", ocr_text="TEST12", needs_attention=["plate_uncertain"], record={},
        evidence={"clip": "clip.mp4", "frames": [{"role": "before", "file": "before.jpg"}, {"role": "entry", "file": "entry.jpg"}], "plate": None},
    )
    db.add(case)
    db.commit()
    body = client.get(f"/api/segments/{segment.id}").json()
    assert body["case_count"] == 1
    summary = body["cases"][0]
    assert datetime.fromisoformat(summary.pop("trigger_at")) == T0
    assert summary == {
        "id": case.id, "segment_id": segment.id, "camera_id": "cam-a", "camera_name": "Camera A",
        "violation_type": "red_light", "vehicle_class": "car", "status": "pending", "plate": None,
        "ocr_status": "uncertain", "ocr_text": "TEST12", "needs_attention": ["plate_uncertain"],
        "thumbnail_url": f"/api/cases/{case.id}/files/entry.jpg",
    }


def test_an_unknown_segment_is_not_found(client, officer):
    assert client.get("/api/segments/99").status_code == 404


def test_the_original_video_is_served_in_parts_for_seeking(client, officer, camera, db, settings):
    segment = add_segment(db, 1, video_path="segments/x/s1.mp4")
    (settings.storage_dir / "segments/x").mkdir(parents=True)
    (settings.storage_dir / "segments/x/s1.mp4").write_bytes(b"0123456789")
    whole = client.get(f"/api/segments/{segment.id}/video")
    assert (whole.status_code, whole.content, whole.headers["content-type"]) == (200, b"0123456789", "video/mp4")
    part = client.get(f"/api/segments/{segment.id}/video", headers={"Range": "bytes=2-5"})
    assert (part.status_code, part.content) == (206, b"2345")
```

- [ ] **Step 2: Run them to see them fail**

Run: `scripts/server.sh sync && scripts/server.sh review-test tests/test_segments.py -q`
Expected: `5 failed, 1 passed`: the GET routes do not exist yet (`405`, since `/api/segments` answers POST only, or `404`); `test_an_unknown_segment_is_not_found` passes already, since no route answers it.

- [ ] **Step 3: Write the case summary, `review/api/src/tvd_review/cases/schemas.py`**

```python
"""The case bodies Part 7 needs: a case's summary, in a segment's page. The whole case comes in Part 8."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from tvd_review.cases.models import Case

ViolationType = Literal["red_light", "wrong_way"]
CaseStatus = Literal["pending", "approved", "rejected", "decided"]
PlateStatus = Literal["read", "uncertain", "unreadable", "no_plate_found", "not_attempted"]
THUMBNAIL_ROLES = ("entry", "estimated_entry", "after", "before", "first_seen")  # the moment of the violation first


def file_url(case_id: int, name: str) -> str:
    return f"/api/cases/{case_id}/files/{name}"


def thumbnail_url(case: Case) -> str | None:
    """The image a list shows for a case; None once its evidence is deleted."""
    files = {frame["role"]: frame["file"] for frame in case.evidence.get("frames", [])}
    role = next((role for role in THUMBNAIL_ROLES if role in files), None)
    return file_url(case.id, files[role]) if role else None


class CaseSummary(BaseModel):
    id: int
    segment_id: int
    camera_id: str
    camera_name: str
    violation_type: ViolationType
    vehicle_class: str
    trigger_at: datetime
    status: CaseStatus
    plate: str | None  # the confirmed plate; null until approved
    ocr_status: PlateStatus
    ocr_text: str | None  # only a suggestion unless ocr_status is read
    needs_attention: list[str]
    thumbnail_url: str | None

    @classmethod
    def of(cls, case: Case) -> CaseSummary:
        return cls(
            id=case.id, segment_id=case.segment_id, camera_id=case.segment.camera_id, camera_name=case.segment.camera.name,
            violation_type=case.violation_type, vehicle_class=case.vehicle_class, trigger_at=case.trigger_at,
            status=case.status, plate=case.plate, ocr_status=case.ocr_status, ocr_text=case.ocr_text,
            needs_attention=list(case.needs_attention), thumbnail_url=thumbnail_url(case),
        )
```

- [ ] **Step 4: Add the segment page bodies**

In `review/api/src/tvd_review/segments/schemas.py`, add after the other imports:

```python
from tvd_review.cases.schemas import CaseSummary
```

and append:

```python
class SegmentDetail(SegmentOut):
    cases: list[CaseSummary]


class SegmentPage(BaseModel):
    items: list[SegmentOut]
    total: int
    page: int
    page_size: int
```

- [ ] **Step 5: Add the routes**

In `review/api/src/tvd_review/segments/routes.py`, the imports become:

```python
from __future__ import annotations

import mimetypes
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import func, select

from tvd_review.cameras.models import Camera
from tvd_review.cases.models import Case
from tvd_review.cases.schemas import CaseSummary
from tvd_review.dependencies import AuthorityOrDevice, CurrentUser, Db
from tvd_review.detection.client import DetectionClient, DetectionError
from tvd_review.schemas import ErrorMessage
from tvd_review.segments.models import Segment
from tvd_review.segments.schemas import SegmentDetail, SegmentOut, SegmentPage, SegmentState
from tvd_review.storage import EmptyUpload, TooLarge
```

and append:

```python
@router.get("/api/segments", response_model=SegmentPage, responses=errors(401))
def list_segments(
    db: Db, user: CurrentUser, camera_id: str | None = None, state: SegmentState | None = None,
    page: Annotated[int, Query(ge=1)] = 1, page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> SegmentPage:
    """Newest first."""
    query = select(Segment)
    if camera_id:
        query = query.where(Segment.camera_id == camera_id)
    if state:
        query = query.where(Segment.state == state)
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    segments = db.scalars(
        query.order_by(Segment.created_at.desc(), Segment.id.desc()).offset((page - 1) * page_size).limit(page_size)
    ).all()
    return SegmentPage(items=[SegmentOut.of(segment) for segment in segments], total=total, page=page, page_size=page_size)


@router.get("/api/segments/{segment_id}", response_model=SegmentDetail, responses=errors(401, 404))
def get_segment(segment_id: int, db: Db, user: CurrentUser) -> SegmentDetail:
    segment = db.get(Segment, segment_id)
    if segment is None:
        raise HTTPException(404, f"No segment {segment_id}")
    cases = db.scalars(select(Case).where(Case.segment_id == segment_id).order_by(Case.trigger_at, Case.id)).all()
    return SegmentDetail(**SegmentOut.of(segment).model_dump(), cases=[CaseSummary.of(case) for case in cases])


@router.get("/api/segments/{segment_id}/video", responses=errors(401, 404))
def get_segment_video(segment_id: int, request: Request, db: Db, user: CurrentUser) -> FileResponse:
    """The video as it came. FileResponse answers range requests, so the browser can seek."""
    segment = db.get(Segment, segment_id)
    path = request.app.state.storage.path(segment.video_path) if segment and segment.video_path else None
    if path is None or not path.is_file():
        raise HTTPException(404, f"No video for segment {segment_id}")
    return FileResponse(path, media_type=mimetypes.guess_type(path.name)[0] or "application/octet-stream")
```

- [ ] **Step 6: Give the routes their access rules**

In `review/api/tests/test_access.py`, add to `ACCESS`:

```python
    ("GET", "/api/segments"): "logged_in",
    ("GET", "/api/segments/{segment_id}"): "logged_in",
    ("GET", "/api/segments/{segment_id}/video"): "logged_in",
```

- [ ] **Step 7: Run the tests to see them pass**

Run: `scripts/server.sh sync && scripts/server.sh review-test -q`
Expected: `93 passed`

- [ ] **Step 8: Commit**

```bash
git add review/api/src/tvd_review/cases/schemas.py review/api/src/tvd_review/segments review/api/tests/test_access.py \
    review/api/tests/test_segments.py
git commit -m "Show the segments, their cases and their videos"
```

---

### Task 8: The worker sends and follows

**Files:**
- Create: `review/api/src/tvd_review/worker.py`
- Test: `review/api/tests/test_worker.py`

**Interfaces:**
- Consumes: `Segment` (Task 2), `Storage` (Task 3), `DetectionClient`, `DetectionError`, `Refused`, `JobGone` (Task 4).
- Produces: `Worker(sessions, detection, storage, clock=utc_now)` with `submit()`, `follow()` and `run_once()`; Task 9 adds `import_one()` and `run()`.

- [ ] **Step 1: Write the failing tests**

`review/api/tests/test_worker.py`:

```python
from datetime import datetime, timezone

import pytest

from tvd_review.db import make_session_factory
from tvd_review.detection.client import JobStatus
from tvd_review.segments.models import Segment
from tvd_review.storage import Storage
from tvd_review.worker import Worker

T0 = datetime(2026, 11, 19, 7, 0, tzinfo=timezone.utc)


@pytest.fixture
def storage(settings):
    return Storage(settings.storage_dir)


@pytest.fixture
def worker(engine, detection, storage, clock):
    return Worker(make_session_factory(engine), detection, storage, clock)


def received(db, storage, content=b"video"):
    """A segment as POST /api/segments leaves it."""
    segment = Segment(camera_id="cam-a", recorded_at=T0, original_filename="a.mp4", submitted_via="device", created_at=T0)
    db.add(segment)
    db.flush()
    segment.video_path = storage.segment_video(segment.id, "a.mp4")
    path = storage.path(segment.video_path)
    path.parent.mkdir(parents=True)
    path.write_bytes(content)
    db.commit()
    return segment.id


def reloaded(db, segment_id):
    db.expire_all()
    return db.get(Segment, segment_id)


def test_a_received_segment_is_submitted_and_queued(worker, detection, db, storage, camera):
    segment_id = received(db, storage, b"the video")
    worker.run_once()
    segment = reloaded(db, segment_id)
    assert (segment.state, segment.service_job_id) == ("queued", "job1")
    assert (detection.submitted[0]["video"], detection.submitted[0]["recorded_at"]) == (b"the video", T0)


def test_a_refused_segment_fails_with_the_services_reason(worker, detection, db, storage, camera, clock):
    detection.refusal = "The video is 1920x1080 but camera cam-a is 1280x720"
    segment_id = received(db, storage)
    worker.run_once()
    segment = reloaded(db, segment_id)
    assert (segment.state, segment.failure, segment.finished_at) == ("failed", detection.refusal, clock.now)


def test_a_segment_waits_while_the_service_is_down(worker, detection, db, storage, camera):
    detection.down = True
    segment_id = received(db, storage)
    worker.run_once()
    assert reloaded(db, segment_id).state == "received"
    detection.down = False
    worker.run_once()
    assert reloaded(db, segment_id).state == "queued"


def test_the_progress_of_a_running_job_is_followed(worker, detection, db, storage, camera):
    segment_id = received(db, storage)
    worker.run_once()
    detection.jobs["job1"] = JobStatus("running", "tracking", 30, 120)
    worker.run_once()
    segment = reloaded(db, segment_id)
    assert (segment.state, segment.stage, segment.frames_done, segment.frames_total) == ("processing", "tracking", 30, 120)


def test_a_failed_job_fails_the_segment(worker, detection, db, storage, camera):
    segment_id = received(db, storage)
    worker.run_once()
    detection.jobs["job1"] = JobStatus("failed", failure="Could not read frame 12")
    worker.run_once()
    assert (reloaded(db, segment_id).state, reloaded(db, segment_id).failure) == ("failed", "Could not read frame 12")


def test_a_job_the_service_deleted_fails_the_segment(worker, detection, db, storage, camera):
    segment_id = received(db, storage)
    worker.run_once()
    detection.forget("job1")
    worker.run_once()
    segment = reloaded(db, segment_id)
    assert segment.state == "failed"
    assert "no longer has job job1" in segment.failure
```

- [ ] **Step 2: Run them to see them fail**

Run: `scripts/server.sh sync && scripts/server.sh review-test tests/test_worker.py -q`
Expected: `ModuleNotFoundError: No module named 'tvd_review.worker'`

- [ ] **Step 3: Write `review/api/src/tvd_review/worker.py`**

```python
"""The worker (design, Section 6.2): a process of its own that moves segments through the detection service.
Each round it submits what was received and follows what the service is working on (and, from Task 9, imports one
finished job). A step the service cannot answer now is left for the next round; a refusal, a failed job or a lost
job ends the segment as failed, with the reason."""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from tvd_review.accounts.sessions import utc_now
from tvd_review.detection.client import DetectionClient, DetectionError, JobGone, Refused
from tvd_review.segments.models import Segment
from tvd_review.storage import Storage

log = logging.getLogger("tvd_review.worker")


class Worker:
    def __init__(
        self, sessions: sessionmaker[Session], detection: DetectionClient, storage: Storage,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self.sessions = sessions
        self.detection = detection
        self.storage = storage
        self.clock = clock

    def run_once(self) -> None:
        self.submit()
        self.follow()

    def submit(self) -> None:
        """Sends each received segment, oldest first. If the service does not answer, the rest wait for the next round."""
        with self.sessions() as db:
            for segment in db.scalars(select(Segment).where(Segment.state == "received").order_by(Segment.id)).all():
                try:
                    job_id = self.detection.submit(self.storage.path(segment.video_path), segment.camera_id, segment.recorded_at)
                except DetectionError as error:
                    log.warning("detection service unavailable, segment %s waits: %s", segment.id, error)
                    return
                except Refused as refusal:
                    self._fail(segment, refusal.reason)
                else:
                    segment.state, segment.service_job_id = "queued", job_id
                    log.info("segment %s sent as job %s", segment.id, job_id)
                db.commit()

    def follow(self) -> None:
        """Asks the service about each segment it has: running becomes processing with its progress, done becomes importing."""
        with self.sessions() as db:
            in_service = select(Segment).where(Segment.state.in_(("queued", "processing"))).order_by(Segment.id)
            for segment in db.scalars(in_service).all():
                try:
                    job = self.detection.job(segment.service_job_id)
                except DetectionError as error:
                    log.warning("detection service unavailable: %s", error)
                    return
                except JobGone:
                    self._fail(segment, f"The detection service no longer has job {segment.service_job_id}")
                else:
                    if job.state == "running":
                        segment.state, segment.stage = "processing", job.stage
                        segment.frames_done, segment.frames_total = job.frames_done, job.frames_total
                    elif job.state == "done":
                        segment.state, segment.stage = "importing", None
                    elif job.state == "failed":
                        self._fail(segment, job.failure or "The detection service failed on this video")
                db.commit()

    def _fail(self, segment: Segment, reason: str) -> None:
        segment.state, segment.failure, segment.finished_at = "failed", reason, self.clock()
        log.info("segment %s failed: %s", segment.id, reason)
```

- [ ] **Step 4: Run the tests to see them pass**

Run: `scripts/server.sh sync && scripts/server.sh review-test -q`
Expected: `99 passed`

- [ ] **Step 5: Commit**

```bash
git add review/api/src/tvd_review/worker.py review/api/tests/test_worker.py
git commit -m "Send received segments to the detection service and follow their jobs"
```

---

### Task 9: The worker imports the results

**Files:**
- Create: `review/api/src/tvd_review/cases/records.py`
- Modify: `review/api/src/tvd_review/worker.py`
- Test: `review/api/tests/test_worker.py`

**Interfaces:**
- Consumes: `Case` (Task 2), `make_record` and `FakeDetectionClient.finish` (Task 4), `Worker` (Task 8), `build_detection` (Task 4), `Settings`.
- Produces: `case_from_record(record, segment_id) -> Case`, `evidence_files(evidence) -> dict[str, str]` (path in the job folder: name in the case folder), `stored_evidence(evidence) -> dict`; `Worker.import_one()`; `run(worker, interval, stop: threading.Event)`; `main()`, started as `python -m tvd_review.worker`.

- [ ] **Step 1: Write the failing tests**

In `review/api/tests/test_worker.py`, the imports become:

```python
import threading
from datetime import datetime, timezone

import pytest
from sqlalchemy import func, select

from fakes import make_record
from tvd_review.cases.models import Case
from tvd_review.cases.records import case_from_record
from tvd_review.db import make_session_factory
from tvd_review.detection.client import JobStatus
from tvd_review.segments.models import Segment
from tvd_review.storage import Storage
from tvd_review.worker import Worker, run
```

and append:

```python
def finish(detection, job_id, *tracks):
    """The service finishes ``job_id`` with one record per track, and has their files."""
    records, files = [], {}
    for track in tracks:
        record, record_files = make_record(job_id, track)
        records.append(record)
        files.update(record_files)
    detection.finish(job_id, records, files)


def count_cases(db):
    return db.scalar(select(func.count()).select_from(Case))


def test_a_finished_job_becomes_cases_with_their_files(worker, detection, db, storage, camera, clock):
    segment_id = received(db, storage)
    worker.run_once()
    finish(detection, "job1", 7, 9)
    worker.run_once()
    segment = reloaded(db, segment_id)
    assert (segment.state, segment.case_count, segment.finished_at) == ("done", 2, clock.now)
    cases = db.scalars(select(Case).order_by(Case.id)).all()
    assert [case.event_id for case in cases] == ["evt-job1-red_light-f00100-t7", "evt-job1-red_light-f00100-t9"]
    case = cases[0]
    assert (case.status, case.vehicle_class, case.ocr_status, case.ocr_text, case.segment_id) == ("pending", "car", "read", "TEST1234", segment_id)
    assert case.trigger_at == datetime(2026, 11, 19, 7, 0, 5, tzinfo=timezone.utc)
    assert case.record["event_id"] == case.event_id
    assert case.evidence == {
        "clip": "clip.mp4",
        "frames": [{"role": "before", "file": "before.jpg"}, {"role": "entry", "file": "entry.jpg"}, {"role": "after", "file": "after.jpg"}],
        "plate": "plate.png",
    }
    folder = storage.path(f"cases/{case.id}")
    assert sorted(path.name for path in folder.iterdir()) == ["after.jpg", "before.jpg", "clip.mp4", "entry.jpg", "plate.png"]
    assert (folder / "clip.mp4").read_bytes() == b"clip evt-job1-red_light-f00100-t7"


def test_an_import_stopped_halfway_goes_on_where_it_was(worker, detection, db, storage, camera):
    segment_id = received(db, storage)
    worker.run_once()
    finish(detection, "job1", 7, 9)
    worker.follow()
    first, _ = make_record("job1", 7)
    db.add(case_from_record(first, segment_id))  # imported before the worker stopped
    db.commit()
    worker.import_one()
    assert [case.event_id for case in db.scalars(select(Case).order_by(Case.id))] == [
        "evt-job1-red_light-f00100-t7", "evt-job1-red_light-f00100-t9",
    ]
    assert reloaded(db, segment_id).case_count == 2


def test_a_clip_sent_twice_gives_its_cases_twice(worker, detection, db, storage, camera):
    first, second = received(db, storage), received(db, storage)
    worker.run_once()
    finish(detection, "job1", 7)
    finish(detection, "job2", 7)
    worker.run_once()
    worker.run_once()  # one import per round
    assert (reloaded(db, first).case_count, reloaded(db, second).case_count) == (1, 1)
    assert count_cases(db) == 2


def test_results_the_service_deleted_fail_the_segment(worker, detection, db, storage, camera):
    segment_id = received(db, storage)
    worker.run_once()
    finish(detection, "job1", 7)
    detection.results["job1"][1].clear()  # the records are there, their files are not
    worker.run_once()
    segment = reloaded(db, segment_id)
    assert segment.state == "failed"
    assert "missing" in segment.failure
    assert count_cases(db) == 0
    assert not storage.path("cases/1").exists()


def test_an_import_waits_while_the_service_is_down(worker, detection, db, storage, camera):
    segment_id = received(db, storage)
    worker.run_once()
    finish(detection, "job1", 7)
    worker.follow()
    detection.down = True
    worker.import_one()
    assert (reloaded(db, segment_id).state, count_cases(db)) == ("importing", 0)
    detection.down = False
    worker.import_one()
    assert (reloaded(db, segment_id).state, count_cases(db)) == ("done", 1)


def test_a_failing_round_does_not_stop_the_worker(caplog):
    stop = threading.Event()

    class Flaky:
        rounds = 0

        def run_once(self):
            self.rounds += 1
            if self.rounds == 1:
                raise RuntimeError("the database is restarting")
            stop.set()

    flaky = Flaky()
    run(flaky, 0, stop)
    assert flaky.rounds == 2
    assert "worker round failed" in caplog.text
```

- [ ] **Step 2: Run them to see them fail**

Run: `scripts/server.sh sync && scripts/server.sh review-test tests/test_worker.py -q`
Expected: `ModuleNotFoundError: No module named 'tvd_review.cases.records'`

- [ ] **Step 3: Write `review/api/src/tvd_review/cases/records.py`**

```python
"""From the detection service's record (schema version 2, docs/event_schema.md) to a case, and its evidence files."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from tvd_review.cases.models import Case


def parse_time(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value) if value else None


def case_from_record(record: dict[str, Any], segment_id: int) -> Case:
    """A pending case. The OCR's text is kept as it came: only the review (Part 8) confirms a plate."""
    plate = record.get("license_plate") or {}
    times = record["time"]
    return Case(
        segment_id=segment_id, event_id=record["event_id"], violation_type=record["violation_type"],
        vehicle_class=record["track"]["class_name"], trigger_at=parse_time(times["trigger_at"]),
        start_at=parse_time(times.get("start_at")), end_at=parse_time(times.get("end_at")), why=record["why"],
        needs_attention=list(record.get("needs_attention", [])), signal_source=record.get("signal_source"),
        ocr_status=plate.get("status", "not_attempted"), ocr_text=plate.get("text"), ocr_agreement=plate.get("agreement"),
        status="pending", evidence={}, record=record,
    )


def evidence_files(evidence: dict[str, Any]) -> dict[str, str]:
    """The files to copy, as {path in the service's job folder: name in the case folder}. The names are the
    contract's EvidenceFileName: clip.mp4, <role>.jpg and plate.png."""
    files = {}
    if evidence.get("clip"):
        files[evidence["clip"]] = "clip.mp4"
    for frame in evidence.get("frames", []):
        files[frame["image"]] = f"{frame['role']}.jpg"
    if evidence.get("plate_crop"):
        files[evidence["plate_crop"]] = "plate.png"
    return files


def stored_evidence(evidence: dict[str, Any]) -> dict[str, Any]:
    """What a case keeps of its evidence: the names of its files in its folder, by kind."""
    return {
        "clip": "clip.mp4" if evidence.get("clip") else None,
        "frames": [{"role": frame["role"], "file": f"{frame['role']}.jpg"} for frame in evidence.get("frames", [])],
        "plate": "plate.png" if evidence.get("plate_crop") else None,
    }
```

- [ ] **Step 4: Add the import and the loop to the worker**

In `review/api/src/tvd_review/worker.py`, the module's docstring becomes:

```python
"""The worker (design, Section 6.2): a process of its own that moves segments through the detection service.
Each round it submits what was received, follows what the service is working on, and imports one finished job.
A step the service cannot answer now is left for the next round; a refusal, a failed job or a lost job ends the
segment as failed, with the reason."""
```

the imports become:

```python
from __future__ import annotations

import logging
import signal
import threading
from collections.abc import Callable
from datetime import datetime
from typing import Any, Protocol

from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from tvd_review.accounts.sessions import utc_now
from tvd_review.cases.models import Case
from tvd_review.cases.records import case_from_record, evidence_files, stored_evidence
from tvd_review.db import make_engine, make_session_factory
from tvd_review.detection import build_detection
from tvd_review.detection.client import DetectionClient, DetectionError, JobGone, Refused
from tvd_review.segments.models import Segment
from tvd_review.settings import Settings
from tvd_review.storage import Storage
```

`run_once` becomes:

```python
    def run_once(self) -> None:
        self.submit()
        self.follow()
        self.import_one()
```

add these methods to `Worker`, after `follow`:

```python
    def import_one(self) -> None:
        """Imports the oldest finished job: one case per record, its files copied, each case committed on its own.
        An event already imported is skipped, so a worker stopped halfway goes on where it was."""
        with self.sessions() as db:
            segment = db.scalars(select(Segment).where(Segment.state == "importing").order_by(Segment.id).limit(1)).first()
            if segment is None:
                return
            job_id = segment.service_job_id
            try:
                records = self.detection.records(job_id)
            except DetectionError as error:
                log.warning("detection service unavailable, the import of segment %s waits: %s", segment.id, error)
                return
            except (JobGone, Refused) as error:
                self._fail(segment, f"The results of job {job_id} could not be read: {error}")
                db.commit()
                return
            for record in records:
                if db.scalar(select(Case.id).where(Case.event_id == record["event_id"])) is not None:
                    continue
                case = case_from_record(record, segment.id)
                db.add(case)
                db.flush()  # gives the case its id, which names its folder
                folder = f"cases/{case.id}"
                try:
                    self._copy_files(job_id, record["evidence"], case.id)
                except DetectionError as error:
                    db.rollback()
                    self.storage.delete_folder(folder)
                    log.warning("detection service unavailable, the import of segment %s waits: %s", segment.id, error)
                    return
                except JobGone as error:
                    db.rollback()
                    self.storage.delete_folder(folder)
                    self._fail(segment, f"The files of job {job_id} are missing: {error}")
                    db.commit()
                    return
                case.evidence = stored_evidence(record["evidence"])
                db.commit()
            segment.state = "done"
            segment.case_count = db.scalar(select(func.count()).select_from(Case).where(Case.segment_id == segment.id))
            segment.finished_at = self.clock()
            db.commit()
            log.info("segment %s done: %s cases", segment.id, segment.case_count)

    def _copy_files(self, job_id: str, evidence: dict[str, Any], case_id: int) -> None:
        for source, name in evidence_files(evidence).items():
            self.detection.download(job_id, source, self.storage.path(self.storage.case_file(case_id, name)))
```

and append, after the class:

```python
class Round(Protocol):
    def run_once(self) -> None: ...


def run(worker: Round, interval: float, stop: threading.Event) -> None:
    """Rounds until ``stop`` is set. A round that fails is logged, and the next one tries again."""
    while not stop.is_set():
        try:
            worker.run_once()
        except Exception:
            log.exception("worker round failed")
        stop.wait(interval)


def main() -> None:
    """python -m tvd_review.worker: the settings are the API's (REVIEW_* variables). SIGTERM ends it after its round."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    settings = Settings()
    engine = make_engine(settings.database_url)
    worker = Worker(make_session_factory(engine), build_detection(settings), Storage(settings.storage_dir))
    stop = threading.Event()
    for signal_number in (signal.SIGTERM, signal.SIGINT):
        signal.signal(signal_number, lambda *_: stop.set())
    log.info("worker started: detection %s, a round every %s s", settings.detection_mode, settings.worker_interval_seconds)
    try:
        run(worker, settings.worker_interval_seconds, stop)
    finally:
        engine.dispose()
        log.info("worker stopped")


if __name__ == "__main__":
    main()
```

- [ ] **Step 5: Run the tests to see them pass**

Run: `scripts/server.sh sync && scripts/server.sh review-test -q`
Expected: `105 passed`

- [ ] **Step 6: Commit**

```bash
git add review/api/src/tvd_review/cases/records.py review/api/src/tvd_review/worker.py review/api/tests/test_worker.py
git commit -m "Import the detection service's records as pending cases with their evidence"
```

---

### Task 10: The evidence files

**Files:**
- Create: `review/api/src/tvd_review/cases/routes.py`
- Modify: `review/api/src/tvd_review/app.py`, `review/api/tests/test_access.py`
- Test: `review/api/tests/test_case_files.py`

**Interfaces:**
- Consumes: `Case` (Task 2), `Storage.case_file` (Task 3), the evidence shape of Task 9.
- Produces: `GET /api/cases/{case_id}/files/{name}`, `name` one of the contract's `EvidenceFileName`.

- [ ] **Step 1: Write the failing tests**

`review/api/tests/test_case_files.py`:

```python
from datetime import datetime, timezone

import pytest

from tvd_review.cases.models import Case
from tvd_review.segments.models import Segment

T0 = datetime(2026, 11, 19, 7, 0, tzinfo=timezone.utc)


@pytest.fixture
def stored_case(db, camera, settings):
    """A case with a clip and one image, as the worker leaves it."""
    segment = Segment(camera_id="cam-a", recorded_at=T0, original_filename="a.mp4", submitted_via="device", created_at=T0)
    db.add(segment)
    db.flush()
    case = Case(
        segment_id=segment.id, event_id="evt-1", violation_type="red_light", vehicle_class="car", trigger_at=T0,
        why="Crossed the stop line", ocr_status="read", ocr_text="TEST1234", record={},
        evidence={"clip": "clip.mp4", "frames": [{"role": "entry", "file": "entry.jpg"}], "plate": None},
    )
    db.add(case)
    db.commit()
    folder = settings.storage_dir / f"cases/{case.id}"
    folder.mkdir(parents=True)
    (folder / "clip.mp4").write_bytes(b"0123456789")
    (folder / "entry.jpg").write_bytes(b"jpeg bytes")
    return case


@pytest.fixture
def officer(make_account, log_in):
    make_account(username="canbo")
    log_in("canbo")


def test_an_evidence_image_is_served_with_its_type(client, officer, stored_case):
    response = client.get(f"/api/cases/{stored_case.id}/files/entry.jpg")
    assert (response.status_code, response.content, response.headers["content-type"]) == (200, b"jpeg bytes", "image/jpeg")


def test_the_clip_is_served_in_parts_for_seeking(client, officer, stored_case):
    response = client.get(f"/api/cases/{stored_case.id}/files/clip.mp4", headers={"Range": "bytes=0-3"})
    assert (response.status_code, response.content) == (206, b"0123")


def test_a_file_the_case_does_not_keep_is_not_found(client, officer, stored_case):
    assert client.get(f"/api/cases/{stored_case.id}/files/plate.png").status_code == 404


def test_the_files_of_an_unknown_case_are_not_found(client, officer):
    assert client.get("/api/cases/99/files/clip.mp4").status_code == 404
```

- [ ] **Step 2: Run them to see them fail**

Run: `scripts/server.sh sync && scripts/server.sh review-test tests/test_case_files.py -q`
Expected: `2 failed, 2 passed`: the two files that exist are not served yet; the two "not found" tests pass already, since no route answers.

- [ ] **Step 3: Write `review/api/src/tvd_review/cases/routes.py`**

```python
"""GET /api/cases/{case_id}/files/{name}: one evidence file, once the session is checked (design, Section 8.5).
Part 8 adds the review routes here."""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse

from tvd_review.cases.models import Case
from tvd_review.dependencies import CurrentUser, Db
from tvd_review.schemas import ErrorMessage

router = APIRouter(tags=["cases"])

EvidenceFileName = Literal["clip.mp4", "before.jpg", "entry.jpg", "after.jpg", "estimated_entry.jpg", "first_seen.jpg", "plate.png"]
MEDIA_TYPES = {".mp4": "video/mp4", ".jpg": "image/jpeg", ".png": "image/png"}


def kept_files(evidence: dict[str, Any]) -> set[str]:
    names = {evidence.get("clip"), evidence.get("plate"), *(frame["file"] for frame in evidence.get("frames", []))}
    return {name for name in names if name}


@router.get("/api/cases/{case_id}/files/{name}", responses={401: {"model": ErrorMessage}, 404: {"model": ErrorMessage}})
def case_file(case_id: int, name: EvidenceFileName, request: Request, db: Db, user: CurrentUser) -> FileResponse:
    """FileResponse answers range requests, so the browser can seek in the clip."""
    storage = request.app.state.storage
    case = db.get(Case, case_id)
    path = storage.path(storage.case_file(case_id, name))
    if case is None or name not in kept_files(case.evidence) or not path.is_file():
        raise HTTPException(404, f"Case {case_id} has no file {name}")
    return FileResponse(path, media_type=MEDIA_TYPES[path.suffix])
```

- [ ] **Step 4: Add the router and its access rule**

In `review/api/src/tvd_review/app.py`, add after the other router imports:

```python
from tvd_review.cases.routes import router as cases_router
```

and after `app.include_router(segments_router)`:

```python
    app.include_router(cases_router)
```

In `review/api/tests/test_access.py`, add to `ACCESS`:

```python
    ("GET", "/api/cases/{case_id}/files/{name}"): "logged_in",
```

- [ ] **Step 5: Run the tests to see them pass**

Run: `scripts/server.sh sync && scripts/server.sh review-test -q`
Expected: `109 passed`

- [ ] **Step 6: Commit**

```bash
git add review/api/src/tvd_review/cases/routes.py review/api/src/tvd_review/app.py review/api/tests/test_access.py \
    review/api/tests/test_case_files.py
git commit -m "Serve the evidence files of a case, with ranges for the clip"
```

---

### Task 11: The detection service in the health report

**Files:**
- Modify: `review/api/src/tvd_review/health.py`, `review/api/src/tvd_review/app.py`
- Test: `review/api/tests/test_health.py`

**Interfaces:**
- Consumes: `DetectionClient.health()` (Task 4).
- Produces: `DetectionCheck(client)`, named `detection`, not critical: when it is not "ok", the API is `degraded`, not `failing` (design, Section 9).

- [ ] **Step 1: Change and add the tests**

In `review/api/tests/test_health.py`, add after the other imports:

```python
from fakes import FakeDetectionClient
```

`test_health_is_ok_when_the_database_answers` becomes:

```python
def test_health_is_ok_when_the_database_and_the_detection_service_answer(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "checks": {"database": "ok", "detection": "ok"}}
```

in `test_health_fails_when_the_database_does_not_answer`, the app is made with the fake client, so that no test reaches the real service:

```python
    with TestClient(create_app(broken, hasher=hasher, clock=clock, detection=FakeDetectionClient())) as client:
```

and append:

```python
def test_health_is_degraded_while_the_detection_service_does_not_answer(client, detection):
    detection.down = True
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "degraded", "checks": {"database": "ok", "detection": "unreachable: ConnectError"}}
```

- [ ] **Step 2: Run them to see them fail**

Run: `scripts/server.sh sync && scripts/server.sh review-test tests/test_health.py -q`
Expected: `2 failed, 3 passed`: the report has no `detection` yet.

- [ ] **Step 3: Write the check**

Append to `review/api/src/tvd_review/health.py`, after `DatabaseCheck`:

```python
class DetectionCheck(HealthCheck):
    """The detection service. Without it segments wait, and the rest of the app works: so it is not critical."""

    name = "detection"
    critical = False

    def __init__(self, client: DetectionClient) -> None:
        self.client = client

    def run(self) -> str:
        return self.client.health()
```

and add to its imports:

```python
from tvd_review.detection.client import DetectionClient
```

In `review/api/src/tvd_review/app.py`, the health import becomes `from tvd_review.health import DatabaseCheck, DetectionCheck`, and the checks:

```python
    app.state.checks = [DatabaseCheck(engine), DetectionCheck(app.state.detection)]
```

- [ ] **Step 4: Run the tests to see them pass**

Run: `scripts/server.sh sync && scripts/server.sh review-test -q`
Expected: `110 passed`

- [ ] **Step 5: Commit**

```bash
git add review/api/src/tvd_review/health.py review/api/src/tvd_review/app.py review/api/tests/test_health.py
git commit -m "Report whether the detection service answers"
```

---

### Task 12: The offline demo: recordings

**Files:**
- Create: `review/api/src/tvd_review/detection/recorded.py`, `detection/export.py`
- Modify: `review/api/src/tvd_review/detection/__init__.py`, `review/api/src/tvd_review/cli.py`
- Test: `review/api/tests/test_recorded.py`

**Interfaces:**
- Consumes: `DetectionClient` and its values and exceptions (Task 4), `evidence_files` (Task 9), `HttpDetectionClient` (Task 4).
- Produces: `file_sha256(path) -> str`; `RecordedDetectionClient(folder: Path, replay_seconds: float = 20, clock=time.time)`; `export_recording(client, job_id, video, recordings) -> Path`; `build_detection` returns the recorded client when `detection_mode` is `recorded`; the command `python -m tvd_review.cli export-recording <job_id> <video> [--to folder] [--detection-url url]`.
- A recording is the folder `<recordings>/<SHA-256 of the video>/` holding `records.json`, the files the records name at their paths, and `recording.json` (`job_id`, `video`, `cameras`), written last: a folder without it is not a recording.

- [ ] **Step 1: Write the failing tests**

`review/api/tests/test_recorded.py`:

```python
from datetime import datetime, timezone

import pytest

from fakes import FakeDetectionClient, make_record
from tvd_review.cli import main
from tvd_review.detection.client import JobGone, JobStatus, Refused
from tvd_review.detection.export import export_recording
from tvd_review.detection.recorded import RecordedDetectionClient, file_sha256

T0 = datetime(2026, 11, 19, 7, 0, tzinfo=timezone.utc)


@pytest.fixture
def video(tmp_path):
    path = tmp_path / "cam-a.mp4"
    path.write_bytes(b"the video")
    return path


@pytest.fixture
def service(video):
    """The detection service after job1 on ``video``: one record, with its files."""
    detection = FakeDetectionClient()
    job_id = detection.submit(video, "cam-a", T0)
    record, files = make_record(job_id, 7)
    detection.finish(job_id, [record], files)
    return detection


@pytest.fixture
def recordings(tmp_path, service, video):
    export_recording(service, "job1", video, tmp_path / "recordings")
    return tmp_path / "recordings"


def test_export_saves_the_records_their_files_and_the_cameras(tmp_path, service, video):
    folder = export_recording(service, "job1", video, tmp_path / "recordings")
    assert folder.name == file_sha256(video)
    name = "evt-job1-red_light-f00100-t7"
    assert sorted(path.relative_to(folder).as_posix() for path in folder.rglob("*") if path.is_file()) == [
        f"clips/{name}.mp4", f"evidence/{name}_after.jpg", f"evidence/{name}_before.jpg", f"evidence/{name}_entry.jpg",
        f"plates/{name}_f00100.png", "recording.json", "records.json",
    ]


def test_export_refuses_a_job_that_is_not_done(tmp_path, service, video):
    service.jobs["job1"] = JobStatus("running", "tracking", 10, 100)
    with pytest.raises(ValueError, match="running"):
        export_recording(service, "job1", video, tmp_path / "recordings")


def test_a_video_without_a_recording_is_refused(tmp_path, video):
    with pytest.raises(Refused, match="No recording"):
        RecordedDetectionClient(tmp_path / "recordings").submit(video, "cam-a", T0)


def test_a_recording_replays_its_progress_then_its_results(tmp_path, recordings, video, service):
    now = [1000.0]
    client = RecordedDetectionClient(recordings, replay_seconds=20, clock=lambda: now[0])
    job_id = client.submit(video, "cam-a", T0)
    assert client.job(job_id).state == "running"
    now[0] += 10
    assert client.job(job_id).frames_done == 50
    now[0] += 10
    assert client.job(job_id).state == "done"
    record = client.records(job_id)[0]
    assert record["event_id"] == f"evt-{job_id}-red_light-f00100-t7"  # each replay is a job of its own
    client.download(job_id, record["evidence"]["clip"], tmp_path / "clip.mp4")
    assert (tmp_path / "clip.mp4").read_bytes() == b"clip evt-job1-red_light-f00100-t7"
    assert client.cameras() == service.service_cameras


def test_a_replay_goes_on_after_the_worker_restarts(recordings, video):
    job_id = RecordedDetectionClient(recordings, clock=lambda: 1000.0).submit(video, "cam-a", T0)
    assert RecordedDetectionClient(recordings, clock=lambda: 1100.0).job(job_id).state == "done"


def test_a_file_outside_the_recording_is_refused(tmp_path, recordings, video):
    client = RecordedDetectionClient(recordings)
    job_id = client.submit(video, "cam-a", T0)
    with pytest.raises(JobGone):
        client.download(job_id, "../../cam-a.mp4", tmp_path / "copy.mp4")


def test_the_export_command_says_why_it_cannot_export(tmp_path, video, capsys):
    arguments = ["export-recording", "job1", str(video), "--to", str(tmp_path / "recordings"), "--detection-url", "http://127.0.0.1:1"]
    assert main(arguments) == 2
    assert capsys.readouterr().err.startswith("export-recording: ")
```

- [ ] **Step 2: Run them to see them fail**

Run: `scripts/server.sh sync && scripts/server.sh review-test tests/test_recorded.py -q`
Expected: `ModuleNotFoundError: No module named 'tvd_review.detection.export'`

- [ ] **Step 3: Write `review/api/src/tvd_review/detection/recorded.py`**

```python
"""The recorded client (design, Section 10): the detection service's results saved once, then replayed without the
service, so that the whole app runs on a laptop with no GPU and no VPN. An upload is matched to a recording by the
SHA-256 of its video; its job's progress is replayed over ``replay_seconds``."""

from __future__ import annotations

import copy
import hashlib
import json
import shutil
import time
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

from tvd_review.detection.client import DetectionClient, JobGone, JobStatus, Refused, ServiceCamera

REPLAY_FRAMES = 100


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        while chunk := source.read(1 << 20):
            digest.update(chunk)
    return digest.hexdigest()


class RecordedDetectionClient(DetectionClient):
    def __init__(self, folder: Path, replay_seconds: float = 20, clock: Callable[[], float] = time.time) -> None:
        self.folder = folder
        self.replay_seconds = replay_seconds
        self.clock = clock

    def _recordings(self) -> list[Path]:
        return sorted(path.parent for path in self.folder.glob("*/recording.json"))

    def _recording(self, job_id: str) -> tuple[Path, float]:
        """A job's recording and when it was submitted: both are in its id, so a restarted worker still knows them."""
        try:
            _, prefix, millis = job_id.split("-")
            folder = next(path for path in self._recordings() if path.name.startswith(prefix))
            return folder, int(millis) / 1000
        except (ValueError, StopIteration):
            raise JobGone(f"No recording for job {job_id}") from None

    def cameras(self) -> list[ServiceCamera]:
        cameras: dict[str, ServiceCamera] = {}
        for folder in self._recordings():
            for camera in json.loads((folder / "recording.json").read_text(encoding="utf-8"))["cameras"]:
                cameras[camera["camera_id"]] = ServiceCamera(
                    camera["camera_id"], list(camera["rules"]), camera["motion"], tuple(camera["frame_size"])
                )
        return list(cameras.values())

    def submit(self, video: Path, camera_id: str, recorded_at: datetime) -> str:
        digest = file_sha256(video)
        if not (self.folder / digest / "recording.json").is_file():
            raise Refused("No recording of this video: save one with python -m tvd_review.cli export-recording")
        return f"rec-{digest[:16]}-{int(self.clock() * 1000)}"

    def job(self, job_id: str) -> JobStatus:
        _, submitted = self._recording(job_id)
        share = (self.clock() - submitted) / self.replay_seconds
        if share >= 1:
            return JobStatus("done", None, REPLAY_FRAMES, REPLAY_FRAMES)
        return JobStatus("running", "tracking", int(share * REPLAY_FRAMES), REPLAY_FRAMES)

    def records(self, job_id: str) -> list[dict[str, Any]]:
        """The recorded events, renamed for this job: a clip sent twice gives new cases, as with the service."""
        folder, _ = self._recording(job_id)
        original = json.loads((folder / "recording.json").read_text(encoding="utf-8"))["job_id"]
        events = copy.deepcopy(json.loads((folder / "records.json").read_text(encoding="utf-8"))["events"])
        for event in events:
            event["event_id"] = event["event_id"].replace(original, job_id)
        return events

    def download(self, job_id: str, path: str, target: Path) -> None:
        folder, _ = self._recording(job_id)
        source = (folder / path).resolve()
        if folder.resolve() not in source.parents or not source.is_file():
            raise JobGone(f"No file {path} in the recording")
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)

    def health(self) -> str:
        return "ok" if self._recordings() else f"no recording in {self.folder}"
```

- [ ] **Step 4: Write `review/api/src/tvd_review/detection/export.py`**

```python
"""Saves a finished job of the detection service as a recording, for the recorded client."""

from __future__ import annotations

import json
from pathlib import Path

from tvd_review.cases.records import evidence_files
from tvd_review.detection.client import DetectionClient
from tvd_review.detection.recorded import file_sha256


def export_recording(client: DetectionClient, job_id: str, video: Path, recordings: Path) -> Path:
    """``video`` is the file the job was made from: its SHA-256 names the recording. Returns the recording's folder."""
    status = client.job(job_id)
    if status.state != "done":
        raise ValueError(f"Job {job_id} is {status.state}, not done")
    records = client.records(job_id)
    folder = recordings / file_sha256(video)
    folder.mkdir(parents=True, exist_ok=True)
    for record in records:
        for source in evidence_files(record["evidence"]):
            client.download(job_id, source, folder / source)
    (folder / "records.json").write_text(json.dumps({"schema_version": 2, "events": records}, ensure_ascii=False), encoding="utf-8")
    cameras = [
        {"camera_id": camera.camera_id, "rules": camera.rules, "motion": camera.motion, "frame_size": list(camera.frame_size)}
        for camera in client.cameras()
    ]
    recording = {"job_id": job_id, "video": video.name, "cameras": cameras}
    (folder / "recording.json").write_text(json.dumps(recording, ensure_ascii=False), encoding="utf-8")  # last: it marks a whole recording
    return folder
```

- [ ] **Step 5: Build the recorded client from the settings**

`review/api/src/tvd_review/detection/__init__.py` becomes:

```python
"""How the app reaches the detection service: one interface, an HTTP and a recorded implementation (design, Section 5)."""

from tvd_review.detection.client import DetectionClient
from tvd_review.settings import Settings


def build_detection(settings: Settings) -> DetectionClient:
    """The client the settings name: the service over HTTP, or the recordings for the offline demo."""
    if settings.detection_mode == "recorded":
        from tvd_review.detection.recorded import RecordedDetectionClient

        return RecordedDetectionClient(settings.recordings_dir)
    from tvd_review.detection.http import HttpDetectionClient

    return HttpDetectionClient(settings.detection_url)
```

- [ ] **Step 6: Add the `export-recording` command**

In `review/api/src/tvd_review/cli.py`, the docstring gains the line

```
    python -m tvd_review.cli export-recording <job id> <video> [--to review/local/recordings]   (no database needed)
```

the imports gain:

```python
from tvd_review.detection.client import DetectionError, JobGone, Refused
from tvd_review.detection.export import export_recording
from tvd_review.detection.http import HttpDetectionClient
```

in `main`, after the `load-cameras` parser:

```python
    export = commands.add_parser("export-recording", help="save a finished job of the detection service for the recorded client")
    export.add_argument("job_id")
    export.add_argument("video", type=Path, help="the video the job was made from")
    export.add_argument("--to", type=Path, default=Path("review/local/recordings"))
    export.add_argument("--detection-url", default="http://127.0.0.1:8040")
```

and after `args = parser.parse_args(argv)`:

```python
    if args.command == "export-recording":
        try:
            folder = export_recording(HttpDetectionClient(args.detection_url), args.job_id, args.video, args.to)
        except (DetectionError, JobGone, Refused, ValueError, OSError) as error:
            print(f"export-recording: {error}", file=sys.stderr)
            return 2
        files = sum(1 for path in folder.rglob("*") if path.is_file())
        print(f"saved {folder} ({files} files)")
        return 0
```

- [ ] **Step 7: Run the tests to see them pass**

Run: `scripts/server.sh sync && scripts/server.sh review-test -q`
Expected: `117 passed`

- [ ] **Step 8: Commit**

```bash
git add review/api/src/tvd_review/detection review/api/src/tvd_review/cli.py review/api/tests/test_recorded.py
git commit -m "Replay saved detection results for the offline demo"
```

---

### Task 13: Run it for real on the server

**Files:** none (a check of Tasks 1 to 12 together, against the real detection service).

**Interfaces:**
- Consumes: the `review` database of Part 6's Task 11, in the `tvd-review-testdb` container; the detection service `tvd-service` on `127.0.0.1:8040` of the server; the clip `data/traffic_video_modified.mp4` there (on the server only: it is not in git).
- Produces: the database migrated to 0002 with the three cameras; two processed segments and their cases; a recording of the first job in the server's `review/local/recordings/`; nothing left running.

Real plates must not reach this machine's terminal: the commands below print counts and states only.

- [ ] **Step 1: Install, migrate, load the cameras**

```bash
scripts/server.sh sync
scripts/server.sh review "pip install -q -e 'review/api[dev]'"
scripts/server.sh review "REVIEW_DATABASE_URL=postgresql+psycopg://postgres:\$(cat review/local/test-db.password)@127.0.0.1:55432/review alembic -c review/api/alembic.ini upgrade head"
scripts/server.sh review "REVIEW_DATABASE_URL=postgresql+psycopg://postgres:\$(cat review/local/test-db.password)@127.0.0.1:55432/review python -m tvd_review.cli load-cameras review/config/cameras.yaml"
```

Expected: `Running upgrade 0001 -> 0002, Cameras, segments and cases (Part 7).`, then `added rlr_occasions-C`, `added traffic_video_modified`, `added video-test`.

- [ ] **Step 2: Write the development settings on the server, and start the API and the worker**

The settings go in a file under `outputs/review-dev/` (git-ignored, never synced back), read by both processes. The camera key is drawn at random, for this run only.

```bash
scripts/server.sh run "mkdir -p outputs/review-dev && printf '%s\n' REVIEW_DATABASE_URL=postgresql+psycopg://postgres:\$(cat review/local/test-db.password)@127.0.0.1:55432/review REVIEW_STORAGE_DIR=outputs/review-dev/storage REVIEW_CAMERA_KEY=\$(openssl rand -hex 16) REVIEW_WORKER_INTERVAL_SECONDS=3 > outputs/review-dev/dev.env"
scripts/server.sh review "set -a && . outputs/review-dev/dev.env && set +a && (nohup uvicorn --factory tvd_review.main:build --host 127.0.0.1 --port 8051 < /dev/null > outputs/review-dev/api.log 2>&1 & echo \$! > outputs/review-dev/api.pid)"
scripts/server.sh review "set -a && . outputs/review-dev/dev.env && set +a && (nohup python -m tvd_review.worker < /dev/null > outputs/review-dev/worker.log 2>&1 & echo \$! > outputs/review-dev/worker.pid)"
scripts/server.sh run "sleep 3; curl -s localhost:8051/api/health; echo; tail -1 outputs/review-dev/worker.log"
```

Expected: `{"status":"ok","checks":{"database":"ok","detection":"ok"}}` (or `degraded` with the service's reason, when another user fills the shared GPU), then the worker's `worker started: detection http, a round every 3.0 s`.

- [ ] **Step 3: Log in and look at the cameras**

```bash
scripts/server.sh run "curl -s -c outputs/review-dev/cookies.txt -o /dev/null -w '%{http_code}\n' -H 'Content-Type: application/json' -d '{\"username\": \"truongphong\", \"password\": \"doi-mat-khau-nay\"}' localhost:8051/api/auth/login"
scripts/server.sh run "curl -s -b outputs/review-dev/cookies.txt localhost:8051/api/cameras | python3 -c 'import json,sys; [print(c[\"camera_id\"], c[\"in_detection\"], c[\"rules\"]) for c in json.load(sys.stdin)]'"
```

Expected:
```
200
rlr_occasions-C True ['red_light']
traffic_video_modified True ['red_light']
video-test True ['wrong_way']
```

- [ ] **Step 4: Upload a segment as the authority, and watch it**

```bash
scripts/server.sh run "curl -s -b outputs/review-dev/cookies.txt -F video=@data/traffic_video_modified.mp4 -F camera_id=traffic_video_modified -F recorded_at=2026-11-19T14:00:00+07:00 localhost:8051/api/segments | python3 -c 'import json,sys; s=json.load(sys.stdin); print(s[\"id\"], s[\"state\"], s[\"submitted_via\"])'"
scripts/server.sh run "for i in \$(seq 60); do s=\$(curl -s -b outputs/review-dev/cookies.txt localhost:8051/api/segments/1 | python3 -c 'import json,sys; s=json.load(sys.stdin); print(s[\"state\"], s[\"stage\"], s[\"progress\"], s[\"case_count\"])'); echo \"\$s\"; case \"\$s\" in done*|failed*) break;; esac; sleep 10; done | uniq"
```

Expected: `1 received web`, then the states in order, for example `queued None None 0`, `processing tracking 0.1...`, `processing camera motion ...`, `processing evidence ...`, and last `done None None 2` (the detection service found 2 records in this clip in Part 4). It takes about 2 minutes, more when the shared GPU is busy.

- [ ] **Step 5: Fetch an evidence file, whole and in part**

```bash
scripts/server.sh run "curl -s -b outputs/review-dev/cookies.txt -o /dev/null -w '%{http_code} %{content_type}\n' localhost:8051/api/cases/1/files/clip.mp4"
scripts/server.sh run "curl -s -b outputs/review-dev/cookies.txt -o /dev/null -w '%{http_code}\n' -H 'Range: bytes=0-99' localhost:8051/api/cases/1/files/clip.mp4"
```

Expected: `200 video/mp4`, then `206`.

- [ ] **Step 6: Send the same clip again as a device**

```bash
scripts/server.sh run "curl -s -H \"X-Camera-Key: \$(sed -n s/^REVIEW_CAMERA_KEY=//p outputs/review-dev/dev.env)\" -F video=@data/traffic_video_modified.mp4 -F camera_id=traffic_video_modified -F recorded_at=2026-11-19T14:10:00+07:00 localhost:8051/api/segments | python3 -c 'import json,sys; s=json.load(sys.stdin); print(s[\"id\"], s[\"state\"], s[\"submitted_via\"])'"
scripts/server.sh run "for i in \$(seq 60); do s=\$(curl -s -b outputs/review-dev/cookies.txt localhost:8051/api/segments/2 | python3 -c 'import json,sys; print(json.load(sys.stdin)[\"state\"])'); case \"\$s\" in done|failed) echo \$s; break;; esac; sleep 10; done"
scripts/server.sh run "curl -s -b outputs/review-dev/cookies.txt 'localhost:8051/api/segments?state=done' | python3 -c 'import json,sys; p=json.load(sys.stdin); print(p[\"total\"], [s[\"case_count\"] for s in p[\"items\"]])'"
```

Expected: `2 received device`, then `done`, then `2 [2, 2]`: the clip sent twice gives its cases twice (design, Section 10).

- [ ] **Step 7: Save the first job as a recording**

```bash
scripts/server.sh run "docker exec tvd-review-testdb psql -U postgres -d review -tAc 'SELECT service_job_id FROM review.segments WHERE id = 1' > outputs/review-dev/job1.txt"
scripts/server.sh review "python -m tvd_review.cli export-recording \$(cat outputs/review-dev/job1.txt) data/traffic_video_modified.mp4 --to review/local/recordings"
```

Expected: `saved review/local/recordings/<64 hex digits> (<n> files)`: `records.json`, `recording.json`, and per record its clip, its frames and its plate image when it has one. The server keeps it in `review/local/`, which `scripts/server.sh sync` never touches; to demo offline on a laptop, copy that folder into the laptop's `review/local/recordings/` (git-ignored: it holds real footage and plates) and run the app with `REVIEW_DETECTION_MODE=recorded`.

- [ ] **Step 8: Stop the API and the worker**

Only these two processes are stopped, by their saved ids: the server is shared.

```bash
scripts/server.sh run "kill \$(cat outputs/review-dev/api.pid) \$(cat outputs/review-dev/worker.pid) && rm outputs/review-dev/api.pid outputs/review-dev/worker.pid outputs/review-dev/cookies.txt"
scripts/server.sh run "sleep 2; tail -1 outputs/review-dev/worker.log; curl -s -o /dev/null -w '%{http_code}\n' localhost:8051/api/health || true"
```

Expected: `worker stopped`, then `000`.

- [ ] **Step 9: Run the whole suite once more, then merge**

Run: `scripts/server.sh review-test -q`
Expected: `117 passed`

```bash
git switch main
git merge --ff-only review/part-7
git branch -d review/part-7
```

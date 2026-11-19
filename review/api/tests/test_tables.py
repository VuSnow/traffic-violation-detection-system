import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError

from tvd_review.accounts.models import User
from tvd_review.db import Base, in_app_schemas


def test_migrations_create_exactly_the_tables_of_the_models(engine):
    with engine.connect() as connection:
        context = MigrationContext.configure(connection, opts={"include_schemas": True, "include_name": in_app_schemas})
        differences = compare_metadata(context, Base.metadata)
    assert differences == []


def test_migrations_can_be_undone_and_done_again(alembic_cfg, engine):
    command.downgrade(alembic_cfg, "base")
    assert "review" not in inspect(engine).get_schema_names()
    command.upgrade(alembic_cfg, "head")
    assert {"users", "sessions"} <= set(inspect(engine).get_table_names(schema="review"))


def test_usernames_are_unique(db):
    for _ in range(2):
        db.add(User(username="trung", password_hash="x", full_name="A", title="B", unit="C", role="officer"))
    with pytest.raises(IntegrityError, match="uq_users_username"):
        db.commit()


def test_only_the_two_roles_are_stored(db):
    db.add(User(username="ai", password_hash="x", full_name="A", title="B", unit="C", role="admin"))
    with pytest.raises(IntegrityError, match="ck_users_role_known"):
        db.commit()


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

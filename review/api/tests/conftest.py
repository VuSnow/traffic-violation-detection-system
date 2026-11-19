"""Fixtures shared by the tests. Tests that touch the database need REVIEW_TEST_DATABASE_URL: a PostgreSQL server on
which they may create a database. Each run creates its own database, migrates it, and drops it at the end."""

from __future__ import annotations

import os
import uuid
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

import tvd_review.all_models  # noqa: F401  (puts every table in Base.metadata)
from tvd_review.db import Base, make_session_factory
from tvd_review.settings import Settings
import itertools
from collections.abc import Callable

from tvd_review.accounts.models import Role, User
from tvd_review.accounts.passwords import Argon2PasswordHasher, PasswordHasher
from tvd_review.accounts.service import create_account
from datetime import datetime, timedelta, timezone
from fastapi import FastAPI
from fastapi.testclient import TestClient

from tvd_review.app import create_app
from fakes import CAMERA_KEY, FakeDetectionClient
from tvd_review.cameras.models import Camera
import yaml

from tvd_review.decisions.rules import FineRulesFile, load_fine_rules
from datetime import date

from tvd_review.cases.models import Case
from tvd_review.plates import format_plate
from tvd_review.registry.models import Owner, Vehicle
from tvd_review.segments.models import Segment

API_DIR = Path(__file__).resolve().parents[1]


def alembic_config(url: str) -> Config:
    """Alembic's settings, migrating ``url`` rather than REVIEW_DATABASE_URL."""
    config = Config(str(API_DIR / "alembic.ini"))
    config.attributes["database_url"] = url
    return config


@pytest.fixture(scope="session")
def database_url() -> Iterator[str]:
    admin_url = os.environ.get("REVIEW_TEST_DATABASE_URL")
    if not admin_url:
        pytest.fail(
            "Set REVIEW_TEST_DATABASE_URL to a PostgreSQL server where the tests may create a database, "
            "e.g. postgresql+psycopg://postgres:<password>@127.0.0.1:55432/postgres",
            pytrace=False,
        )
    name = f"review_test_{uuid.uuid4().hex[:8]}"
    admin = create_engine(admin_url, isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        connection.execute(text(f'CREATE DATABASE "{name}"'))
    url = make_url(admin_url).set(database=name).render_as_string(hide_password=False)
    try:
        command.upgrade(alembic_config(url), "head")
        yield url
    finally:
        with admin.connect() as connection:
            connection.execute(text(f'DROP DATABASE "{name}" WITH (FORCE)'))
        admin.dispose()


@pytest.fixture(scope="session")
def engine(database_url: str) -> Iterator[Engine]:
    engine = create_engine(database_url)
    yield engine
    engine.dispose()


@pytest.fixture(scope="session")
def alembic_cfg(database_url: str) -> Config:
    return alembic_config(database_url)


@pytest.fixture
def settings(database_url: str, engine: Engine, tmp_path: Path) -> Iterator[Settings]:
    """The settings of a test API, on the test database, with its own storage folder. After the test, every table is emptied."""
    yield Settings(database_url=database_url, storage_dir=tmp_path / "storage", camera_key=CAMERA_KEY, _env_file=None)
    tables = ", ".join(table.fullname for table in Base.metadata.sorted_tables)
    with engine.begin() as connection:
        connection.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))


@pytest.fixture
def db(settings: Settings, engine: Engine) -> Iterator[Session]:
    session = make_session_factory(engine)()
    yield session
    session.close()


PASSWORD = "mat-khau-thu-nghiem"
TITLES = {Role.AUTHORITY: "Trưởng phòng", Role.OFFICER: "Cán bộ"}


@pytest.fixture(scope="session")
def hasher() -> PasswordHasher:
    return Argon2PasswordHasher()


@pytest.fixture
def make_account(db: Session, hasher: PasswordHasher) -> Callable[..., User]:
    """Creates and commits an account whose password is PASSWORD."""
    numbers = itertools.count(1)

    def make(role: Role = Role.OFFICER, username: str | None = None) -> User:
        user = create_account(
            db, hasher, username=username or f"{role.value}{next(numbers)}", password=PASSWORD,
            full_name="Nguyễn Văn Thử", title=TITLES[role], unit="Phòng CSGT (giả lập)", role=role,
        )
        db.commit()
        return user

    return make


class FakeClock:
    """A clock for SessionStore that moves only when told to."""

    def __init__(self, start: datetime) -> None:
        self.now = start

    def __call__(self) -> datetime:
        return self.now

    def advance(self, **delta: float) -> None:
        self.now += timedelta(**delta)


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock(datetime(2026, 11, 19, 8, 0, tzinfo=timezone.utc))


@pytest.fixture
def app(settings: Settings, hasher: PasswordHasher, clock: FakeClock, detection: FakeDetectionClient) -> FastAPI:
    return create_app(settings, hasher=hasher, clock=clock, detection=detection)


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app) as client:
        yield client


@pytest.fixture
def log_in(client: TestClient) -> Callable[..., None]:
    """Logs ``client`` in; it keeps the session cookie for the next requests."""

    def go(username: str, password: str = PASSWORD) -> None:
        response = client.post("/api/auth/login", json={"username": username, "password": password})
        assert response.status_code == 200, response.text

    return go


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


FINE_RULES_FILE = API_DIR.parent / "config" / "fine_rules.yaml"


@pytest.fixture
def fine_rules(db: Session) -> None:
    """The project's fine rules and legal bases, loaded."""
    load_fine_rules(db, FineRulesFile.model_validate(yaml.safe_load(FINE_RULES_FILE.read_text(encoding="utf-8"))))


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

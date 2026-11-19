# Review App, Part 6: API Foundations Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The review API's base: its package and settings, PostgreSQL with the first migration, accounts with Argon2 passwords, login sessions in a cookie, the two roles, `/api/auth/*` and `/api/health`, a command that creates accounts, and two guard tests that every later part extends (access rules per route, and the contract check).

**Architecture:** A new Python package, `tvd_review`, in `review/api/`, separate from the detection service: it has its own `pyproject.toml` and environment, and never imports `tvd`. FastAPI serves the routes; SQLAlchemy 2 maps the tables, all in the PostgreSQL schema `review`; Alembic migrates them. A session is a random token in an HttpOnly cookie, of which the database keeps only the SHA-256.

**Tech Stack:** Python 3.11, FastAPI, SQLAlchemy 2, Alembic, psycopg 3, pydantic-settings, pwdlib (Argon2), PyYAML, pytest, PostgreSQL 16 in Docker.

**Spec:** `docs/superpowers/specs/2026-11-19-review-app-design.md` (Sections 5, 7, 8.1, 9, 11, 12). **Contract:** `review/contract/openapi.yaml`.

**Who builds it:** the user, step by step: every step gives the full code, the command to run, and the output to expect. Every command is run from the project folder on this machine; tests run on ai_server_2 through `scripts/server.sh`, as for the service.

**Status:** run on ai_server_2 on 2026-11-19, task by task, from this plan's own code blocks, in a separate folder (`plan_check6`) with its own environment and database container, since removed. Every failing run and every passing run gave the output written here, 45 tests at the end. Three things were fixed after that run: the tests use `httpx2` (Starlette 1.10 deprecates `httpx` in its test client), `test_access.py` reads the routes from the OpenAPI document (FastAPI 0.165 no longer lists included routes in `app.routes`), and `alembic.ini`'s log format has single `%`. The versions installed then: fastapi 0.165.0, starlette 1.10.0, sqlalchemy 2.1.9, alembic 1.20.1, psycopg 3.3.9, pydantic 2.14.3, pydantic-settings 2.16.3, pwdlib 0.4.2, httpx2 2.16.2, pytest 9.2.0, pyyaml 6.0.3, uvicorn 0.54.0, on Python 3.11.18.

## Global Constraints

- Python 3.11, as on the server. The package is `tvd_review`, in `review/api/src/tvd_review/`. It never imports `tvd`.
- Every table of the app is in the PostgreSQL schema `review`; Alembic keeps its own version table in `public`.
- Settings come only from `REVIEW_*` environment variables or an `.env` file, never from code. No password or database URL enters git; `review/local/` is git-ignored.
- The session cookie: name `tvd_session`, `HttpOnly`, `SameSite=Strict`, `Path=/`, `Max-Age` = `session_hours` × 3600, `session_hours` 8 by default.
- Passwords are hashed with Argon2id (pwdlib). A login's username is 1 to 64 characters, its password 1 to 256.
- Exactly two roles, `authority` and `officer`, checked by the API on every route that needs them.
- Errors are `{"detail": "<a sentence in English>"}`; the web app shows its own Vietnamese messages.
- Every route the API has is in `review/contract/openapi.yaml`, with the same path, method, success status, and body field names.
- The OpenAPI page is at `/api/docs` and its document at `/api/openapi.json`, behind nginx's `/api` proxy (Part 10).
- Tests run on ai_server_2, against the PostgreSQL server named by `REVIEW_TEST_DATABASE_URL`.
- Commit messages have no `Co-Authored-By` line.

## Review Focus

These inputs are implied by the spec but no other test would exercise them. Each has its test in the task that owns the code.

- A username typed with spaces around it: it should log in (Task 6, `test_spaces_around_the_username_are_ignored`).
- A huge password: it should be refused before Argon2 spends time on it (Task 6, `test_a_huge_password_is_refused_before_hashing`).
- One account logged in from two browsers: logging out in one should leave the other logged in (Task 5, `test_two_sessions_of_one_account_are_independent`).
- An account deleted while logged in: its cookie should stop working at once (Task 5, `test_deleting_an_account_ends_its_sessions`).
- The same username twice in the accounts file: the second should be skipped, not crash the command (Task 10, `test_a_username_twice_in_the_file_is_created_once`).

## File Structure

```
review/
  contract/openapi.yaml            (exists) the API contract
  config/accounts.example.yaml     the shape of the accounts file, with placeholder passwords
  local/                           git-ignored: the real accounts file
  api/
    pyproject.toml                 the package, its dependencies, pytest settings
    alembic.ini                    Alembic's settings
    migrations/
      env.py                       how Alembic reaches the database
      script.py.mako               the template of new migrations
      versions/0001_accounts.py    the review schema, users and sessions
    src/tvd_review/
      __init__.py
      settings.py                  Settings, from REVIEW_* variables
      db.py                        Base (schema "review"), engines, sessions, which schemas Alembic compares
      all_models.py                imports every module that defines tables
      schemas.py                   ErrorMessage, shared by every route
      dependencies.py              get_db, current_user, require_role, and their Annotated shortcuts
      health.py                    HealthCheck, DatabaseCheck, overall(), GET /api/health
      app.py                       create_app(): the FastAPI app and its state
      main.py                      build(): the app as uvicorn starts it
      cli.py                       python -m tvd_review.cli create-accounts <file>
      accounts/
        __init__.py
        models.py                  Role, User, LoginSession
        passwords.py               PasswordHasher, Argon2PasswordHasher
        service.py                 create_account, find_account, authenticate
        sessions.py                SessionStore, hash_token, utc_now
        schemas.py                 LoginRequest, Account
        routes.py                  POST /api/auth/login, POST /api/auth/logout, GET /api/auth/me
    tests/
      conftest.py                  test database, settings, app, client, accounts, clock
      test_settings.py  test_tables.py  test_passwords.py  test_accounts.py  test_sessions.py
      test_auth_routes.py  test_health.py  test_access.py  test_contract.py  test_cli.py
scripts/server.sh                  gains review/ in sync, and the review-test and review commands
.gitignore                         gains review/local/ and the web app's build folders
```

---

### Task 0: Branch, server environment and test database

**Files:**
- Modify: `.gitignore`
- Modify: `scripts/server.sh`

**Interfaces:**
- Produces: `scripts/server.sh review-test [pytest args]` (runs pytest in `review/api` on the server, with the review environment and `REVIEW_TEST_DATABASE_URL` set) and `scripts/server.sh review <command>` (runs a command in the project folder with the review environment). The PostgreSQL container `tvd-review-testdb` on `127.0.0.1:55432` of the server, user `postgres`, password `review-test`.

- [ ] **Step 1: Start the branch**

```bash
git switch -c review/part-6
```

Expected: `Switched to a new branch 'review/part-6'`

- [ ] **Step 2: Keep real plates, passwords and build files out of git**

Append to `.gitignore`:

```gitignore

# The review app: real plates and passwords stay on this machine; the web app's build files are rebuilt
review/local/
review/web/node_modules/
review/web/dist/
```

Run: `git check-ignore -v review/local/accounts.yaml`
Expected: `.gitignore:<line>:review/local/	review/local/accounts.yaml`

- [ ] **Step 3: Teach `scripts/server.sh` about the review app**

Replace the whole of `scripts/server.sh` with:

```bash
#!/usr/bin/env bash
# Work on the GPU server from this machine.
#   scripts/server.sh sync               make the server's src/, tests/, configs/, scripts/, docker/, review/, pyproject.toml, .dockerignore and .gitignore the same as here
#   scripts/server.sh test [args]        run pytest there, e.g. scripts/server.sh test tests/tvd -q -k "yolo and notebooks"
#   scripts/server.sh run <command>      run a command there, in the project folder, with the tvd environment first on PATH
#   scripts/server.sh review-test [args] run the review API's tests there, in review/api, with the review environment
#   scripts/server.sh review <command>   run a command there, in the project folder, with the review environment first on PATH
set -euo pipefail
HOST="${TVD_SERVER:-20.0.14.182}"
REMOTE_DIR="${TVD_REMOTE_DIR:-workspace/dungvu/traffic-violation-detection-system}"
REMOTE_ENV="${TVD_REMOTE_ENV:-workspace/dungvu/envs/tvd}"
REVIEW_ENV="${TVD_REVIEW_ENV:-workspace/dungvu/envs/review}"
# The review tests' PostgreSQL server: the tvd-review-testdb container. Each test run creates, then drops, its own database there.
# Its password stays on the server, in review/local/test-db.password (git-ignored, never synced).
SSH=(ssh -o ConnectTimeout=20 -o ServerAliveInterval=10 -o ServerAliveCountMax=3)

remote() {
    "${SSH[@]}" "$HOST" "cd ~/$REMOTE_DIR && export PATH=~/$REMOTE_ENV/bin:\$PATH && $*"
}

remote_review() {
    "${SSH[@]}" "$HOST" "cd ~/$REMOTE_DIR && export PATH=~/$REVIEW_ENV/bin:\$PATH REVIEW_TEST_DATABASE_URL=postgresql+psycopg://postgres:\$(cat review/local/test-db.password)@127.0.0.1:55432/postgres && $*"
}

case "${1:-}" in
    sync)
        # --delete removes files deleted or renamed here, so the server never runs a test that no longer exists.
        # Excluded files are neither copied nor deleted: each machine keeps its own caches, install records,
        # web build files, and review/local/ (real plates and passwords are never copied to the shared server).
        rsync -az --delete --timeout=60 -e "${SSH[*]}" --exclude '__pycache__/' --exclude '*.egg-info/' \
            --exclude 'node_modules/' --exclude 'dist/' --exclude 'review/local/' \
            src tests configs scripts docker review pyproject.toml .dockerignore .gitignore "$HOST:$REMOTE_DIR/"
        echo "synced to $HOST:$REMOTE_DIR"
        ;;
    test)
        shift
        # printf %q quotes each argument again, so that one with spaces reaches pytest as one argument.
        args=""
        if [ $# -gt 0 ]; then args=$(printf '%q ' "$@"); fi
        remote python -m pytest "$args"
        ;;
    run)
        shift
        remote "$@"
        ;;
    review-test)
        shift
        args=""
        if [ $# -gt 0 ]; then args=$(printf '%q ' "$@"); fi
        remote_review "cd review/api && python -m pytest $args"
        ;;
    review)
        shift
        remote_review "$@"
        ;;
    *)
        echo "usage: scripts/server.sh sync | test [pytest args] | run <command> | review-test [pytest args] | review <command>" >&2
        exit 2
        ;;
esac
```

Run: `bash -n scripts/server.sh && scripts/server.sh; echo "exit $?"`
Expected:
```
usage: scripts/server.sh sync | test [pytest args] | run <command> | review-test [pytest args] | review <command>
exit 2
```

- [ ] **Step 4: Start the test database on the server**

```bash
scripts/server.sh run "mkdir -p review/local && (umask 077 && openssl rand -hex 16 > review/local/test-db.password)"
scripts/server.sh run "docker run -d --name tvd-review-testdb --restart unless-stopped -e POSTGRES_PASSWORD=\$(cat review/local/test-db.password) -p 127.0.0.1:55432:5432 postgres:16"
scripts/server.sh run "sleep 5; docker exec tvd-review-testdb pg_isready -U postgres"
```

Expected: a container id, then `/var/run/postgresql:5432 - accepting connections`. The port is bound to `127.0.0.1` only: nobody else on the shared server's network reaches it.

- [ ] **Step 5: Create the review environment on the server**

```bash
scripts/server.sh run "/opt/conda/bin/conda create -y -p ~/workspace/dungvu/envs/review python=3.11"
scripts/server.sh review "python --version"
```

Expected: conda's `# To activate this environment` message, then `Python 3.11.<n>`. Like the `tvd` environment, it is made with `-p`, so the shared `/opt/conda/envs` list is untouched.

- [ ] **Step 6: Commit**

```bash
git add .gitignore scripts/server.sh
git commit -m "Prepare the review app: ignored folders, server commands"
```

---

### Task 1: The package and its settings

**Files:**
- Create: `review/api/pyproject.toml`
- Create: `review/api/src/tvd_review/__init__.py`
- Create: `review/api/src/tvd_review/settings.py`
- Test: `review/api/tests/test_settings.py`

**Interfaces:**
- Produces: `Settings` (pydantic-settings) with `database_url: str`, `session_hours: float = 8`, `cookie_name: str = "tvd_session"`, `cookie_secure: bool = False`, read from `REVIEW_DATABASE_URL`, `REVIEW_SESSION_HOURS`, `REVIEW_COOKIE_NAME`, `REVIEW_COOKIE_SECURE`. Tests build it with `Settings(database_url=..., _env_file=None)`.

- [ ] **Step 1: Write the package files**

`review/api/pyproject.toml`:

```toml
[build-system]
requires = ["setuptools>=69"]
build-backend = "setuptools.build_meta"

[project]
name = "tvd-review"
version = "0.1.0"
description = "The review app's API: camera segments in, review of candidate violations, register lookup and penalty decisions"
requires-python = ">=3.11"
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
]

[project.optional-dependencies]
dev = ["pytest>=8.3", "httpx2>=2.16"]  # Starlette's test client prefers httpx2; with httpx it warns

[tool.setuptools.packages.find]
where = ["src"]

[tool.pytest.ini_options]
testpaths = ["tests"]
```

`review/api/src/tvd_review/__init__.py`:

```python
"""The review app's API: camera segments in, review of candidate violations, register lookup and penalty decisions.

Design: docs/superpowers/specs/2026-11-19-review-app-design.md. Contract: review/contract/openapi.yaml.
It talks to the detection service only over HTTP, and never imports ``tvd``.
"""
```

- [ ] **Step 2: Install the package on the server**

```bash
scripts/server.sh sync
scripts/server.sh review "pip install -e 'review/api[dev]'"
```

Expected: the last line starts with `Successfully installed` and names `tvd-review-0.1.0` among the packages.

- [ ] **Step 3: Write the failing test**

`review/api/tests/test_settings.py`:

```python
import pytest
from pydantic import ValidationError

from tvd_review.settings import Settings

URL = "postgresql+psycopg://review:secret@127.0.0.1:55432/review"


def test_settings_come_from_review_variables(monkeypatch):
    monkeypatch.setenv("REVIEW_DATABASE_URL", URL)
    monkeypatch.setenv("REVIEW_SESSION_HOURS", "2")
    settings = Settings(_env_file=None)
    assert settings.database_url == URL
    assert settings.session_hours == 2


def test_defaults_follow_the_design():
    settings = Settings(database_url=URL, _env_file=None)
    assert settings.session_hours == 8
    assert settings.cookie_name == "tvd_session"
    assert settings.cookie_secure is False


def test_a_missing_database_url_is_refused(monkeypatch):
    monkeypatch.delenv("REVIEW_DATABASE_URL", raising=False)
    with pytest.raises(ValidationError, match="database_url"):
        Settings(_env_file=None)


def test_a_session_must_last_some_time():
    with pytest.raises(ValidationError, match="session_hours"):
        Settings(database_url=URL, session_hours=0, _env_file=None)
```

- [ ] **Step 4: Run it to see it fail**

Run: `scripts/server.sh sync && scripts/server.sh review-test tests/test_settings.py -q`
Expected: an error while collecting, ending with `ModuleNotFoundError: No module named 'tvd_review.settings'`

- [ ] **Step 5: Write `review/api/src/tvd_review/settings.py`**

```python
"""The API's settings, read from environment variables named ``REVIEW_<FIELD>``, or from an ``.env`` file in the
folder the API starts from. They are checked when the API starts: a missing or wrong value stops it with a message."""

from __future__ import annotations

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="REVIEW_", env_file=".env", extra="ignore")

    database_url: str = Field(description="SQLAlchemy URL, e.g. postgresql+psycopg://review:secret@127.0.0.1:55432/review")
    session_hours: float = Field(default=8, gt=0, le=24 * 7, description="How long a login lasts (design: 8 hours)")
    cookie_name: str = Field(default="tvd_session", min_length=1, description="The session cookie, as the contract names it")
    cookie_secure: bool = Field(
        default=False, description="True only behind HTTPS; the demo uses http://localhost through an SSH tunnel"
    )
```

- [ ] **Step 6: Run the test to see it pass**

Run: `scripts/server.sh sync && scripts/server.sh review-test tests/test_settings.py -q`
Expected: `4 passed`

- [ ] **Step 7: Commit**

```bash
git add review/api/pyproject.toml review/api/src/tvd_review/__init__.py review/api/src/tvd_review/settings.py review/api/tests/test_settings.py
git commit -m "Start the review API package with its settings"
```

---

### Task 2: The database, the account tables and the first migration

**Files:**
- Create: `review/api/src/tvd_review/db.py`
- Create: `review/api/src/tvd_review/accounts/__init__.py`
- Create: `review/api/src/tvd_review/accounts/models.py`
- Create: `review/api/src/tvd_review/all_models.py`
- Create: `review/api/alembic.ini`
- Create: `review/api/migrations/env.py`
- Create: `review/api/migrations/script.py.mako`
- Create: `review/api/migrations/versions/0001_accounts.py`
- Create: `review/api/tests/conftest.py`
- Test: `review/api/tests/test_tables.py`

**Interfaces:**
- Consumes: `Settings` (Task 1).
- Produces:
  - `db.Base` (declarative base; tables in schema `review` unless they name another), `db.make_engine(url: str) -> Engine`, `db.make_session_factory(engine: Engine) -> sessionmaker[Session]`, `db.in_app_schemas(name, type_, parent_names) -> bool`, `db.APP_SCHEMAS = ("review", "registry")`.
  - `accounts.models.Role` (`StrEnum`: `AUTHORITY = "authority"`, `OFFICER = "officer"`), `accounts.models.User` (`id, username, password_hash, full_name, title, unit, role: str, created_at`), `accounts.models.LoginSession` (`token_hash, user_id, created_at, expires_at`).
  - Fixtures: `database_url` (session; a new migrated database), `engine` (session), `alembic_cfg` (session), `settings` (empties every table after the test), `db` (a `Session` on the test database).
  - Every later part adds its tables to `all_models.py` and a migration after `0001`.

- [ ] **Step 1: Write the test fixtures**

`review/api/tests/conftest.py`:

```python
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
def settings(database_url: str, engine: Engine) -> Iterator[Settings]:
    """The settings of a test API, on the test database. After the test, every table is emptied."""
    yield Settings(database_url=database_url, _env_file=None)
    tables = ", ".join(table.fullname for table in Base.metadata.sorted_tables)
    with engine.begin() as connection:
        connection.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))


@pytest.fixture
def db(settings: Settings, engine: Engine) -> Iterator[Session]:
    session = make_session_factory(engine)()
    yield session
    session.close()
```

- [ ] **Step 2: Write the failing test**

`review/api/tests/test_tables.py`:

```python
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
```

- [ ] **Step 3: Run it to see it fail**

Run: `scripts/server.sh sync && scripts/server.sh review-test tests/test_tables.py -q`
Expected: `ImportError while loading conftest`, ending with `ModuleNotFoundError: No module named 'tvd_review.all_models'`

- [ ] **Step 4: Write `review/api/src/tvd_review/db.py`**

```python
"""The database: the declarative base of every table, and how engines and sessions are made."""

from __future__ import annotations

from typing import Any

from sqlalchemy import Engine, MetaData, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

APP_SCHEMAS = ("review", "registry")  # the app's tables; "registry" holds the simulated vehicle register (Part 8)

# Constraint names follow one pattern, so that a migration written by hand names them as the models do.
NAMING = {
    "pk": "pk_%(table_name)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ix": "ix_%(table_name)s_%(column_0_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
}


class Base(DeclarativeBase):
    """Every table of the app. A table is in the ``review`` schema unless it names another."""

    metadata = MetaData(schema="review", naming_convention=NAMING)


def make_engine(url: str) -> Engine:
    """``pool_pre_ping`` replaces a connection the database closed, as after a restart of PostgreSQL."""
    return create_engine(url, pool_pre_ping=True)


def make_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Objects stay readable after a commit, so a route can commit and then return what it stored."""
    return sessionmaker(engine, expire_on_commit=False)


def in_app_schemas(name: str | None, type_: str, parent_names: dict[str, Any]) -> bool:
    """For Alembic: compare only the app's schemas, not ``public``, where Alembic keeps its version table."""
    return name in APP_SCHEMAS if type_ == "schema" else True
```

- [ ] **Step 5: Write the account tables**

`review/api/src/tvd_review/accounts/__init__.py`:

```python
"""Accounts, passwords and login sessions."""
```

`review/api/src/tvd_review/accounts/models.py`:

```python
"""The accounts' tables: who may log in, and the sessions they opened."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column

from tvd_review.db import Base


class Role(StrEnum):
    AUTHORITY = "authority"  # người có thẩm quyền: reviews, corrects plates, issues decisions
    OFFICER = "officer"  # cán bộ cấp dưới: views only


class User(Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint("role IN ('authority', 'officer')", name="role_known"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    full_name: Mapped[str] = mapped_column(String(128))
    title: Mapped[str] = mapped_column(String(128))  # chức vụ, printed on decisions
    unit: Mapped[str] = mapped_column(String(256))  # đơn vị, printed on decisions
    role: Mapped[str] = mapped_column(String(16))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class LoginSession(Base):
    """One login. The browser holds a random token; this table holds only its SHA-256."""

    __tablename__ = "sessions"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("review.users.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
```

`review/api/src/tvd_review/all_models.py`:

```python
"""Imports every module that defines tables, so that ``Base.metadata`` holds them all, for Alembic and the tests.
Each part that adds tables adds its module here."""

from tvd_review.accounts import models as accounts_models  # noqa: F401
```

- [ ] **Step 6: Set up Alembic**

`review/api/alembic.ini`:

```ini
# Alembic, for the review app's database. The URL comes from REVIEW_DATABASE_URL (see migrations/env.py).
# Run from the project folder: alembic -c review/api/alembic.ini upgrade head
[alembic]
script_location = %(here)s/migrations
file_template = %%(rev)s_%%(slug)s

[loggers]
keys = root,sqlalchemy,alembic

[handlers]
keys = console

[formatters]
keys = generic

[logger_root]
level = WARNING
handlers = console
qualname =

[logger_sqlalchemy]
level = WARNING
handlers =
qualname = sqlalchemy.engine

[logger_alembic]
level = INFO
handlers =
qualname = alembic

[handler_console]
class = StreamHandler
args = (sys.stderr,)
level = NOTSET
formatter = generic

[formatter_generic]
format = %(levelname)-5.5s [%(name)s] %(message)s
```

`review/api/migrations/env.py`:

```python
"""Alembic's entry point. It migrates the database of REVIEW_DATABASE_URL, or the URL a caller put in
``config.attributes["database_url"]``, as the tests do."""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool

import tvd_review.all_models  # noqa: F401  (puts every table in Base.metadata)
from tvd_review.db import Base, in_app_schemas
from tvd_review.settings import Settings

config = context.config
if "database_url" not in config.attributes:  # run from the command line: print what it does
    fileConfig(config.config_file_name)


def run() -> None:
    if context.is_offline_mode():
        raise SystemExit("Offline migrations are not supported: run them against a database")
    url = config.attributes.get("database_url") or Settings().database_url
    engine = create_engine(url, poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(
            connection=connection, target_metadata=Base.metadata, include_schemas=True, include_name=in_app_schemas
        )
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


run()
```

`review/api/migrations/script.py.mako`:

```mako
"""${message}

Revision ID: ${up_revision}
Revises: ${down_revision | comma,n}
Create Date: ${create_date}
"""
from alembic import op
import sqlalchemy as sa
${imports if imports else ""}

revision = ${repr(up_revision)}
down_revision = ${repr(down_revision)}
branch_labels = ${repr(branch_labels)}
depends_on = ${repr(depends_on)}


def upgrade() -> None:
    ${upgrades if upgrades else "pass"}


def downgrade() -> None:
    ${downgrades if downgrades else "pass"}
```

- [ ] **Step 7: Write the first migration**

`review/api/migrations/versions/0001_accounts.py`:

```python
"""Accounts and login sessions (Part 6).

Revision ID: 0001
Revises:
"""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE SCHEMA IF NOT EXISTS review")
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("username", sa.String(64), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("full_name", sa.String(128), nullable=False),
        sa.Column("title", sa.String(128), nullable=False),
        sa.Column("unit", sa.String(256), nullable=False),
        sa.Column("role", sa.String(16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("role IN ('authority', 'officer')", name=op.f("ck_users_role_known")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
        sa.UniqueConstraint("username", name=op.f("uq_users_username")),
        schema="review",
    )
    op.create_table(
        "sessions",
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"], ["review.users.id"], name=op.f("fk_sessions_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("token_hash", name=op.f("pk_sessions")),
        schema="review",
    )
    op.create_index(op.f("ix_sessions_user_id"), "sessions", ["user_id"], schema="review")


def downgrade() -> None:
    op.drop_index(op.f("ix_sessions_user_id"), table_name="sessions", schema="review")
    op.drop_table("sessions", schema="review")
    op.drop_table("users", schema="review")
    op.execute("DROP SCHEMA IF EXISTS review")
```

- [ ] **Step 8: Run the tests to see them pass**

Run: `scripts/server.sh sync && scripts/server.sh review-test -q`
Expected: `8 passed`

- [ ] **Step 9: Commit**

```bash
git add review/api/src/tvd_review/db.py review/api/src/tvd_review/accounts review/api/src/tvd_review/all_models.py \
    review/api/alembic.ini review/api/migrations review/api/tests/conftest.py review/api/tests/test_tables.py
git commit -m "Add the review database: account tables and their first migration"
```

---

### Task 3: Passwords

**Files:**
- Create: `review/api/src/tvd_review/accounts/passwords.py`
- Test: `review/api/tests/test_passwords.py`

**Interfaces:**
- Produces: `PasswordHasher` (abstract: `hash(password: str) -> str`, `verify(password: str, hashed: str) -> bool`) and `Argon2PasswordHasher(PasswordHasher)`.

- [ ] **Step 1: Write the failing test**

`review/api/tests/test_passwords.py`:

```python
from tvd_review.accounts.passwords import Argon2PasswordHasher


def test_a_hash_hides_the_password_and_verifies_it():
    hasher = Argon2PasswordHasher()
    hashed = hasher.hash("mat-khau-dung")
    assert "mat-khau-dung" not in hashed
    assert hashed.startswith("$argon2id$")
    assert hasher.verify("mat-khau-dung", hashed)


def test_a_wrong_password_does_not_verify():
    hasher = Argon2PasswordHasher()
    assert not hasher.verify("mat-khau-sai", hasher.hash("mat-khau-dung"))


def test_the_same_password_hashes_differently_each_time():
    hasher = Argon2PasswordHasher()
    assert hasher.hash("mat-khau") != hasher.hash("mat-khau")
```

- [ ] **Step 2: Run it to see it fail**

Run: `scripts/server.sh sync && scripts/server.sh review-test tests/test_passwords.py -q`
Expected: `ModuleNotFoundError: No module named 'tvd_review.accounts.passwords'`

- [ ] **Step 3: Write `review/api/src/tvd_review/accounts/passwords.py`**

```python
"""Password hashing behind an interface, so that the algorithm can change without touching the accounts' code."""

from __future__ import annotations

from abc import ABC, abstractmethod

from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher


class PasswordHasher(ABC):
    @abstractmethod
    def hash(self, password: str) -> str:
        """A salted hash of ``password``, safe to store."""

    @abstractmethod
    def verify(self, password: str, hashed: str) -> bool:
        """Whether ``password`` is the one ``hashed`` was made from."""


class Argon2PasswordHasher(PasswordHasher):
    """Argon2id, the winner of the Password Hashing Competition, with pwdlib's default cost."""

    def __init__(self) -> None:
        self._context = PasswordHash((Argon2Hasher(),))

    def hash(self, password: str) -> str:
        return self._context.hash(password)

    def verify(self, password: str, hashed: str) -> bool:
        return self._context.verify(password, hashed)
```

- [ ] **Step 4: Run the test to see it pass**

Run: `scripts/server.sh sync && scripts/server.sh review-test tests/test_passwords.py -q`
Expected: `3 passed`

- [ ] **Step 5: Commit**

```bash
git add review/api/src/tvd_review/accounts/passwords.py review/api/tests/test_passwords.py
git commit -m "Hash the review accounts' passwords with Argon2"
```

---

### Task 4: Accounts

**Files:**
- Create: `review/api/src/tvd_review/accounts/service.py`
- Modify: `review/api/tests/conftest.py`
- Test: `review/api/tests/test_accounts.py`

**Interfaces:**
- Consumes: `User`, `Role` (Task 2), `PasswordHasher` (Task 3).
- Produces:
  - `create_account(db: Session, hasher: PasswordHasher, *, username: str, password: str, full_name: str, title: str, unit: str, role: Role) -> User` (flushes, does not commit), `find_account(db: Session, username: str) -> User | None`, `authenticate(db: Session, hasher: PasswordHasher, username: str, password: str) -> User | None`.
  - Fixtures: `hasher` (session), `make_account(role: Role = Role.OFFICER, username: str | None = None) -> User` (commits; password `mat-khau-thu-nghiem`, full name `Nguyễn Văn Thử`, title `Trưởng phòng` or `Cán bộ`, unit `Phòng CSGT (giả lập)`).

- [ ] **Step 1: Add the account fixtures to `review/api/tests/conftest.py`**

Add to the imports at the top:

```python
import itertools
from collections.abc import Callable

from tvd_review.accounts.models import Role, User
from tvd_review.accounts.passwords import Argon2PasswordHasher, PasswordHasher
from tvd_review.accounts.service import create_account
```

Add at the end:

```python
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
```

- [ ] **Step 2: Write the failing test**

`review/api/tests/test_accounts.py`:

```python
from tvd_review.accounts.models import Role
from tvd_review.accounts.service import authenticate, create_account, find_account


def test_an_account_is_stored_with_a_hashed_password(db, hasher):
    user = create_account(
        db, hasher, username="truongphong", password="mat-khau-dung", full_name="Nguyễn Văn A",
        title="Trưởng phòng", unit="Phòng CSGT (giả lập)", role=Role.AUTHORITY,
    )
    db.commit()
    stored = find_account(db, "truongphong")
    assert stored is not None and stored.id == user.id
    assert stored.role == Role.AUTHORITY
    assert stored.password_hash != "mat-khau-dung"


def test_the_right_password_authenticates(db, hasher, make_account):
    make_account(username="canbo")
    user = authenticate(db, hasher, "canbo", "mat-khau-thu-nghiem")
    assert user is not None and user.username == "canbo"


def test_a_wrong_password_or_an_unknown_name_does_not(db, hasher, make_account):
    make_account(username="canbo")
    assert authenticate(db, hasher, "canbo", "mat-khau-sai") is None
    assert authenticate(db, hasher, "khong-co-ai", "mat-khau-thu-nghiem") is None
```

- [ ] **Step 3: Run it to see it fail**

Run: `scripts/server.sh sync && scripts/server.sh review-test tests/test_accounts.py -q`
Expected: `ImportError while loading conftest`, ending with `ModuleNotFoundError: No module named 'tvd_review.accounts.service'`

- [ ] **Step 4: Write `review/api/src/tvd_review/accounts/service.py`**

```python
"""Creating accounts and checking passwords."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from tvd_review.accounts.models import Role, User
from tvd_review.accounts.passwords import PasswordHasher


def create_account(
    db: Session, hasher: PasswordHasher, *, username: str, password: str, full_name: str, title: str, unit: str,
    role: Role,
) -> User:
    """Adds an account, with only the hash of its password. The caller commits."""
    user = User(
        username=username, password_hash=hasher.hash(password), full_name=full_name, title=title, unit=unit,
        role=role.value,
    )
    db.add(user)
    db.flush()
    return user


def find_account(db: Session, username: str) -> User | None:
    return db.scalar(select(User).where(User.username == username))


def authenticate(db: Session, hasher: PasswordHasher, username: str, password: str) -> User | None:
    """The account, if the password is its own; None for a wrong password and for an unknown username alike."""
    user = find_account(db, username)
    if user is None or not hasher.verify(password, user.password_hash):
        return None
    return user
```

- [ ] **Step 5: Run the tests to see them pass**

Run: `scripts/server.sh sync && scripts/server.sh review-test -q`
Expected: `14 passed`

- [ ] **Step 6: Commit**

```bash
git add review/api/src/tvd_review/accounts/service.py review/api/tests/conftest.py review/api/tests/test_accounts.py
git commit -m "Create review accounts and check their passwords"
```

---

### Task 5: Login sessions

**Files:**
- Create: `review/api/src/tvd_review/accounts/sessions.py`
- Modify: `review/api/tests/conftest.py`
- Test: `review/api/tests/test_sessions.py`

**Interfaces:**
- Consumes: `User`, `LoginSession` (Task 2), `make_account` (Task 4).
- Produces:
  - `utc_now() -> datetime` (aware, UTC), `hash_token(token: str) -> str` (SHA-256, 64 hex characters).
  - `SessionStore(db: Session, hours: float, now: Callable[[], datetime] = utc_now)` with `open(user: User) -> str` (the token; flushes; also deletes expired sessions), `user_of(token: str) -> User | None`, `close(token: str) -> None`. The caller commits.
  - Fixture `clock`: a `FakeClock` starting at 2026-11-19 08:00 UTC, called like `utc_now`, moved with `clock.advance(hours=..., minutes=...)`.

- [ ] **Step 1: Add the clock to `review/api/tests/conftest.py`**

Add to the imports at the top:

```python
from datetime import datetime, timedelta, timezone
```

Add at the end:

```python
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
```

- [ ] **Step 2: Write the failing test**

`review/api/tests/test_sessions.py`:

```python
from sqlalchemy import func, select

from tvd_review.accounts.models import LoginSession
from tvd_review.accounts.sessions import SessionStore, hash_token


def test_an_open_session_finds_its_user(db, make_account, clock):
    user = make_account()
    store = SessionStore(db, hours=8, now=clock)
    token = store.open(user)
    db.commit()
    found = store.user_of(token)
    assert found is not None and found.id == user.id


def test_only_the_hash_of_the_token_is_stored(db, make_account, clock):
    token = SessionStore(db, hours=8, now=clock).open(make_account())
    db.commit()
    stored = db.scalars(select(LoginSession)).one()
    assert stored.token_hash == hash_token(token)
    assert len(stored.token_hash) == 64 and token not in stored.token_hash


def test_a_session_lasts_the_configured_hours(db, make_account, clock):
    store = SessionStore(db, hours=8, now=clock)
    token = store.open(make_account())
    db.commit()
    clock.advance(hours=7, minutes=59)
    assert store.user_of(token) is not None
    clock.advance(minutes=1)
    assert store.user_of(token) is None


def test_a_closed_session_finds_no_one(db, make_account, clock):
    store = SessionStore(db, hours=8, now=clock)
    token = store.open(make_account())
    store.close(token)
    db.commit()
    assert store.user_of(token) is None


def test_an_unknown_token_finds_no_one(db, clock):
    assert SessionStore(db, hours=8, now=clock).user_of("khong-ton-tai") is None


def test_opening_a_session_removes_the_expired_ones(db, make_account, clock):
    user = make_account()
    store = SessionStore(db, hours=8, now=clock)
    store.open(user)
    clock.advance(hours=9)
    store.open(user)
    db.commit()
    assert db.scalar(select(func.count()).select_from(LoginSession)) == 1


def test_two_sessions_of_one_account_are_independent(db, make_account, clock):
    user = make_account()
    store = SessionStore(db, hours=8, now=clock)
    first, second = store.open(user), store.open(user)
    store.close(first)
    db.commit()
    assert store.user_of(first) is None
    assert store.user_of(second) is not None


def test_deleting_an_account_ends_its_sessions(db, make_account, clock):
    user = make_account()
    store = SessionStore(db, hours=8, now=clock)
    token = store.open(user)
    db.commit()
    db.delete(user)
    db.commit()
    db.expire_all()  # forget what this session remembers, and ask the database
    assert store.user_of(token) is None
```

- [ ] **Step 3: Run it to see it fail**

Run: `scripts/server.sh sync && scripts/server.sh review-test tests/test_sessions.py -q`
Expected: `ModuleNotFoundError: No module named 'tvd_review.accounts.sessions'`

- [ ] **Step 4: Write `review/api/src/tvd_review/accounts/sessions.py`**

```python
"""Login sessions. The browser keeps a random token in a cookie; the database keeps only its SHA-256,
so that someone who reads the table still cannot open a session."""

from __future__ import annotations

import hashlib
import secrets
from collections.abc import Callable
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete
from sqlalchemy.orm import Session

from tvd_review.accounts.models import LoginSession, User


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class SessionStore:
    def __init__(self, db: Session, hours: float, now: Callable[[], datetime] = utc_now) -> None:
        self.db = db
        self.hours = hours
        self.now = now

    def open(self, user: User) -> str:
        """A new session for ``user``, valid ``hours``; returns its token. Expired sessions are deleted on the way."""
        now = self.now()
        self.db.execute(delete(LoginSession).where(LoginSession.expires_at <= now))
        token = secrets.token_urlsafe(32)
        self.db.add(LoginSession(token_hash=hash_token(token), user_id=user.id, expires_at=now + timedelta(hours=self.hours)))
        self.db.flush()
        return token

    def user_of(self, token: str) -> User | None:
        """The account of a valid session; None for an unknown, closed or expired one."""
        session = self.db.get(LoginSession, hash_token(token))
        if session is None or session.expires_at <= self.now():
            return None
        return self.db.get(User, session.user_id)

    def close(self, token: str) -> None:
        self.db.execute(delete(LoginSession).where(LoginSession.token_hash == hash_token(token)))
```

- [ ] **Step 5: Run the tests to see them pass**

Run: `scripts/server.sh sync && scripts/server.sh review-test -q`
Expected: `22 passed`

- [ ] **Step 6: Commit**

```bash
git add review/api/src/tvd_review/accounts/sessions.py review/api/tests/conftest.py review/api/tests/test_sessions.py
git commit -m "Keep review login sessions as hashed tokens that expire"
```

---

### Task 6: The app and the login routes

**Files:**
- Create: `review/api/src/tvd_review/schemas.py`
- Create: `review/api/src/tvd_review/accounts/schemas.py`
- Create: `review/api/src/tvd_review/dependencies.py`
- Create: `review/api/src/tvd_review/accounts/routes.py`
- Create: `review/api/src/tvd_review/app.py`
- Create: `review/api/src/tvd_review/main.py`
- Modify: `review/api/tests/conftest.py`
- Test: `review/api/tests/test_auth_routes.py`

**Interfaces:**
- Consumes: `Settings` (Task 1), `make_engine`, `make_session_factory` (Task 2), `Role`, `User` (Task 2), `PasswordHasher`, `Argon2PasswordHasher` (Task 3), `authenticate` (Task 4), `SessionStore`, `utc_now` (Task 5).
- Produces:
  - `create_app(settings: Settings, hasher: PasswordHasher | None = None, clock: Callable[[], datetime] = utc_now) -> FastAPI`. Its `app.state` holds `settings`, `engine`, `sessions` (a session factory), `hasher`, `clock`; later parts add theirs.
  - `dependencies.get_db`, `Db = Annotated[Session, Depends(get_db)]`, `dependencies.current_user`, `CurrentUser = Annotated[User, Depends(current_user)]`, `dependencies.require_role(*roles: Role)`, `Authority = Annotated[User, Depends(require_role(Role.AUTHORITY))]`. Every protected route of later parts takes `CurrentUser` or `Authority`.
  - `schemas.ErrorMessage` (`detail: str`), for `responses=` of routes.
  - `main.build() -> FastAPI` for `uvicorn --factory tvd_review.main:build`.
  - Fixtures: `app`, `client` (a `TestClient` that keeps cookies), `log_in(username, password=PASSWORD)`.

- [ ] **Step 1: Add the app fixtures to `review/api/tests/conftest.py`**

Add to the imports at the top:

```python
from fastapi import FastAPI
from fastapi.testclient import TestClient

from tvd_review.app import create_app
```

Add at the end:

```python
@pytest.fixture
def app(settings: Settings, hasher: PasswordHasher, clock: FakeClock) -> FastAPI:
    return create_app(settings, hasher=hasher, clock=clock)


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
```

- [ ] **Step 2: Write the failing test**

`review/api/tests/test_auth_routes.py`:

```python
from tvd_review.accounts.models import Role


def test_logging_in_returns_the_account_and_sets_a_safe_cookie(client, make_account):
    make_account(Role.AUTHORITY, username="truongphong")
    response = client.post("/api/auth/login", json={"username": "truongphong", "password": "mat-khau-thu-nghiem"})
    assert response.status_code == 200
    assert response.json() == {
        "id": 1, "username": "truongphong", "full_name": "Nguyễn Văn Thử", "title": "Trưởng phòng",
        "unit": "Phòng CSGT (giả lập)", "role": "authority",
    }
    cookie = response.headers["set-cookie"].lower()
    assert cookie.startswith("tvd_session=")
    for attribute in ("httponly", "samesite=strict", "max-age=28800", "path=/"):
        assert attribute in cookie


def test_a_wrong_password_is_refused_without_a_cookie(client, make_account):
    make_account(username="canbo")
    response = client.post("/api/auth/login", json={"username": "canbo", "password": "mat-khau-sai"})
    assert response.status_code == 401
    assert response.json() == {"detail": "Wrong username or password"}
    assert "set-cookie" not in response.headers


def test_an_empty_username_is_invalid(client):
    response = client.post("/api/auth/login", json={"username": "", "password": "x"})
    assert response.status_code == 422


def test_spaces_around_the_username_are_ignored(client, make_account):
    make_account(username="canbo")
    response = client.post("/api/auth/login", json={"username": "  canbo ", "password": "mat-khau-thu-nghiem"})
    assert response.status_code == 200


def test_a_huge_password_is_refused_before_hashing(client, make_account):
    make_account(username="canbo")
    response = client.post("/api/auth/login", json={"username": "canbo", "password": "x" * 257})
    assert response.status_code == 422


def test_me_answers_with_the_logged_in_account(client, make_account, log_in):
    make_account(username="canbo")
    log_in("canbo")
    response = client.get("/api/auth/me")
    assert response.status_code == 200
    assert response.json()["username"] == "canbo"
    assert response.json()["role"] == "officer"


def test_me_without_a_session_is_refused(client):
    response = client.get("/api/auth/me")
    assert response.status_code == 401
    assert response.json() == {"detail": "Not logged in, or the session has expired"}


def test_logging_out_ends_the_session_even_for_a_copied_cookie(client, make_account, log_in):
    make_account(username="canbo")
    log_in("canbo")
    token = client.cookies.get("tvd_session")
    response = client.post("/api/auth/logout")
    assert response.status_code == 204
    assert client.get("/api/auth/me", headers={"Cookie": f"tvd_session={token}"}).status_code == 401


def test_a_session_expires_after_eight_hours(client, make_account, log_in, clock):
    make_account(username="canbo")
    log_in("canbo")
    clock.advance(hours=8)
    assert client.get("/api/auth/me").status_code == 401
```

- [ ] **Step 3: Run it to see it fail**

Run: `scripts/server.sh sync && scripts/server.sh review-test tests/test_auth_routes.py -q`
Expected: `ImportError while loading conftest`, ending with `ModuleNotFoundError: No module named 'tvd_review.app'`

- [ ] **Step 4: Write the request and response bodies**

`review/api/src/tvd_review/schemas.py`:

```python
"""Response bodies shared by every part of the API."""

from pydantic import BaseModel


class ErrorMessage(BaseModel):
    detail: str
```

`review/api/src/tvd_review/accounts/schemas.py`:

```python
"""The accounts' request and response bodies, as review/contract/openapi.yaml names them."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, field_validator

from tvd_review.accounts.models import Role


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)  # a limit, so that a huge password cannot keep Argon2 busy

    @field_validator("username", mode="before")
    @classmethod
    def strip_username(cls, value: object) -> object:
        """Spaces pasted around a username are not part of it. A password is kept exactly as typed."""
        return value.strip() if isinstance(value, str) else value


class Account(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    full_name: str
    title: str
    unit: str
    role: Role
```

- [ ] **Step 5: Write `review/api/src/tvd_review/dependencies.py`**

```python
"""What routes ask FastAPI for: a database session, the logged-in account, an account of a given role."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from tvd_review.accounts.models import Role, User
from tvd_review.accounts.sessions import SessionStore


def get_db(request: Request) -> Iterator[Session]:
    """One session per request. Routes commit what they change; anything not committed is rolled back on close."""
    db = request.app.state.sessions()
    try:
        yield db
    finally:
        db.close()


Db = Annotated[Session, Depends(get_db)]


def current_user(request: Request, db: Db) -> User:
    state = request.app.state
    token = request.cookies.get(state.settings.cookie_name)
    user = SessionStore(db, state.settings.session_hours, state.clock).user_of(token) if token else None
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not logged in, or the session has expired")
    return user


CurrentUser = Annotated[User, Depends(current_user)]


def require_role(*roles: Role) -> Callable[[User], User]:
    """A dependency that lets through only accounts of ``roles``: 401 without a session, 403 for another role."""

    def check(user: CurrentUser) -> User:
        if user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Your role may not do this")
        return user

    return check


Authority = Annotated[User, Depends(require_role(Role.AUTHORITY))]
```

- [ ] **Step 6: Write `review/api/src/tvd_review/accounts/routes.py`**

```python
"""POST /api/auth/login, POST /api/auth/logout and GET /api/auth/me."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request, Response, status

from tvd_review.accounts.models import User
from tvd_review.accounts.schemas import Account, LoginRequest
from tvd_review.accounts.service import authenticate
from tvd_review.accounts.sessions import SessionStore
from tvd_review.dependencies import CurrentUser, Db
from tvd_review.schemas import ErrorMessage

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login", response_model=Account, responses={401: {"model": ErrorMessage}})
def login(body: LoginRequest, request: Request, response: Response, db: Db) -> User:
    state = request.app.state
    user = authenticate(db, state.hasher, body.username, body.password)
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong username or password")
    token = SessionStore(db, state.settings.session_hours, state.clock).open(user)
    db.commit()
    response.set_cookie(
        state.settings.cookie_name, token, max_age=round(state.settings.session_hours * 3600), path="/",
        httponly=True, samesite="strict", secure=state.settings.cookie_secure,
    )
    return user


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(request: Request, response: Response, db: Db) -> None:
    """Ends the session of the cookie, if there is one, and clears the cookie. Always 204."""
    state = request.app.state
    token = request.cookies.get(state.settings.cookie_name)
    if token:
        SessionStore(db, state.settings.session_hours, state.clock).close(token)
        db.commit()
    response.delete_cookie(
        state.settings.cookie_name, path="/", httponly=True, samesite="strict", secure=state.settings.cookie_secure
    )


@router.get("/me", response_model=Account, responses={401: {"model": ErrorMessage}})
def me(user: CurrentUser) -> User:
    return user
```

- [ ] **Step 7: Write the app**

`review/api/src/tvd_review/app.py`:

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
from tvd_review.db import make_engine, make_session_factory
from tvd_review.settings import Settings


def create_app(
    settings: Settings, hasher: PasswordHasher | None = None, clock: Callable[[], datetime] = utc_now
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
    app.include_router(accounts_router)
    return app
```

`review/api/src/tvd_review/main.py`:

```python
"""The app as uvicorn starts it: ``uvicorn --factory tvd_review.main:build``. Settings come from REVIEW_* variables."""

from fastapi import FastAPI

from tvd_review.app import create_app
from tvd_review.settings import Settings


def build() -> FastAPI:
    return create_app(Settings())
```

- [ ] **Step 8: Run the tests to see them pass**

Run: `scripts/server.sh sync && scripts/server.sh review-test -q`
Expected: `31 passed`

- [ ] **Step 9: Commit**

```bash
git add review/api/src/tvd_review/schemas.py review/api/src/tvd_review/accounts/schemas.py \
    review/api/src/tvd_review/dependencies.py review/api/src/tvd_review/accounts/routes.py \
    review/api/src/tvd_review/app.py review/api/src/tvd_review/main.py \
    review/api/tests/conftest.py review/api/tests/test_auth_routes.py
git commit -m "Log in and out of the review API with a session cookie"
```

---

### Task 7: Health

**Files:**
- Create: `review/api/src/tvd_review/health.py`
- Modify: `review/api/src/tvd_review/app.py`
- Test: `review/api/tests/test_health.py`

**Interfaces:**
- Consumes: `create_app` (Task 6).
- Produces: `HealthCheck` (abstract; attributes `name: str`, `critical: bool`; method `run() -> str`, `"ok"` or what is wrong), `DatabaseCheck(engine: Engine)`, `Health` (`status: "ok" | "degraded" | "failing"`, `checks: dict[str, str]`), `overall(checks: list[HealthCheck]) -> Health`, the router of `GET /api/health`. `app.state.checks: list[HealthCheck]`; Part 7 appends a non-critical detection check.

- [ ] **Step 1: Write the failing test**

`review/api/tests/test_health.py`:

```python
from fastapi.testclient import TestClient

from tvd_review.app import create_app
from tvd_review.health import HealthCheck, overall


class Fixed(HealthCheck):
    def __init__(self, name: str, critical: bool, result: str) -> None:
        self.name, self.critical, self.result = name, critical, result

    def run(self) -> str:
        return self.result


def test_health_is_ok_when_the_database_answers(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "checks": {"database": "ok"}}


def test_health_fails_when_the_database_does_not_answer(settings, hasher, clock):
    broken = settings.model_copy(update={"database_url": "postgresql+psycopg://nobody:none@127.0.0.1:1/none"})
    with TestClient(create_app(broken, hasher=hasher, clock=clock)) as client:
        response = client.get("/api/health")
    assert response.status_code == 503
    assert response.json()["status"] == "failing"
    assert response.json()["checks"]["database"].startswith("unreachable: ")


def test_a_broken_optional_check_only_degrades():
    report = overall([Fixed("database", True, "ok"), Fixed("detection", False, "unreachable: ConnectError")])
    assert report.status == "degraded"
    assert report.checks == {"database": "ok", "detection": "unreachable: ConnectError"}


def test_a_broken_critical_check_fails():
    report = overall([Fixed("database", True, "unreachable: OperationalError"), Fixed("detection", False, "ok")])
    assert report.status == "failing"
```

- [ ] **Step 2: Run it to see it fail**

Run: `scripts/server.sh sync && scripts/server.sh review-test tests/test_health.py -q`
Expected: `ModuleNotFoundError: No module named 'tvd_review.health'`

- [ ] **Step 3: Write `review/api/src/tvd_review/health.py`**

```python
"""GET /api/health: whether the API can work. Each thing it needs is a HealthCheck, so later parts add theirs."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Literal

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import Engine, text


class HealthCheck(ABC):
    name: str
    critical: bool  # True: without it the API cannot work ("failing"); False: it works, but less ("degraded")

    @abstractmethod
    def run(self) -> str:
        """"ok", or what is wrong, in a few words. Never raises."""


class DatabaseCheck(HealthCheck):
    name = "database"
    critical = True

    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    def run(self) -> str:
        try:
            with self.engine.connect() as connection:
                connection.execute(text("SELECT 1"))
        except Exception as error:  # any failure is a health problem to report, not to raise
            return f"unreachable: {type(error).__name__}"
        return "ok"


class Health(BaseModel):
    status: Literal["ok", "degraded", "failing"]
    checks: dict[str, str]


def overall(checks: list[HealthCheck]) -> Health:
    results = {check.name: check.run() for check in checks}
    broken = [check for check in checks if results[check.name] != "ok"]
    if any(check.critical for check in broken):
        return Health(status="failing", checks=results)
    return Health(status="degraded" if broken else "ok", checks=results)


router = APIRouter(tags=["health"])


@router.get("/api/health", response_model=Health, responses={503: {"model": Health}})
def health(request: Request) -> JSONResponse:
    report = overall(request.app.state.checks)
    return JSONResponse(status_code=503 if report.status == "failing" else 200, content=report.model_dump())
```

- [ ] **Step 4: Register the check and the route in `review/api/src/tvd_review/app.py`**

Add to the imports:

```python
from tvd_review.health import DatabaseCheck
from tvd_review.health import router as health_router
```

After `app.state.clock = clock`, add:

```python
    app.state.checks = [DatabaseCheck(engine)]
```

After `app.include_router(accounts_router)`, add:

```python
    app.include_router(health_router)
```

- [ ] **Step 5: Run the tests to see them pass**

Run: `scripts/server.sh sync && scripts/server.sh review-test -q`
Expected: `35 passed`

- [ ] **Step 6: Commit**

```bash
git add review/api/src/tvd_review/health.py review/api/src/tvd_review/app.py review/api/tests/test_health.py
git commit -m "Report the review API's health"
```

---

### Task 8: Access rules for every route

**Files:**
- Test: `review/api/tests/test_access.py`

**Interfaces:**
- Consumes: `app`, `client`, `make_account`, `log_in` (fixtures), `Authority` (Task 6).
- Produces: `ACCESS`, the table of who may call each route: `"anyone"`, `"logged_in"`, `"authority"`, or `"authority_or_device"` (Part 7's upload). Every later part adds a row for each route it adds; `test_every_route_has_an_access_rule` fails until it does.

- [ ] **Step 1: Write the test**

`review/api/tests/test_access.py`:

```python
"""Who may call each route, checked against the API itself: a role hidden only in the web app is not enough
(design, Section 2). Each part adds a row for each route it adds."""

import re

from tvd_review.accounts.models import Role
from tvd_review.dependencies import Authority

ACCESS = {
    ("POST", "/api/auth/login"): "anyone",
    ("POST", "/api/auth/logout"): "anyone",
    ("GET", "/api/auth/me"): "logged_in",
    ("GET", "/api/health"): "anyone",
}
PROTECTED = {"logged_in", "authority", "authority_or_device"}
AUTHORITY_ONLY = {"authority", "authority_or_device"}


def routes(app):
    """The API's routes, read from its OpenAPI document: FastAPI keeps included routers as private objects."""
    return {
        (method.upper(), path)
        for path, item in app.openapi()["paths"].items()
        for method in item
        if method in ("get", "post", "put", "patch", "delete")
    }


def call(client, method, path):
    """Any id will do: the role checks come before the route looks anything up, and before the body is read."""
    url = re.sub(r"\{[^}]+\}", "1", path)
    return client.request(method, url, json={} if method in ("POST", "PUT", "PATCH") else None)


def test_every_route_has_an_access_rule(app):
    assert routes(app) == set(ACCESS)


def test_protected_routes_refuse_a_caller_without_a_session(client):
    for (method, path), rule in ACCESS.items():
        if rule in PROTECTED:
            assert call(client, method, path).status_code == 401, (method, path)


def test_officers_pass_logged_in_routes_and_are_refused_authority_routes(client, make_account, log_in):
    make_account(Role.OFFICER, username="canbo")
    log_in("canbo")
    for (method, path), rule in ACCESS.items():
        if rule not in PROTECTED:
            continue  # "anyone" routes are not called: POST /api/auth/logout would end this very session
        status = call(client, method, path).status_code
        if rule in AUTHORITY_ONLY:
            assert status == 403, (method, path)
        elif rule == "logged_in":
            assert status not in (401, 403), (method, path)


def test_authorities_pass_every_role_check(client, make_account, log_in):
    make_account(Role.AUTHORITY, username="truongphong")
    log_in("truongphong")
    for (method, path), rule in ACCESS.items():
        if rule in PROTECTED:
            assert call(client, method, path).status_code not in (401, 403), (method, path)


def test_require_role_lets_through_only_the_named_roles(app, client, make_account, log_in):
    @app.get("/only-authority")
    def only_authority(user: Authority) -> dict[str, str]:
        return {"username": user.username}

    make_account(Role.OFFICER, username="canbo")
    make_account(Role.AUTHORITY, username="truongphong")
    assert client.get("/only-authority").status_code == 401
    log_in("canbo")
    assert client.get("/only-authority").status_code == 403
    log_in("truongphong")
    assert client.get("/only-authority").json() == {"username": "truongphong"}
```

- [ ] **Step 2: Run it**

Run: `scripts/server.sh sync && scripts/server.sh review-test tests/test_access.py -q`
Expected: `5 passed`. The code it checks exists already, so there is no failing run first. To see that it guards anything, comment out `("GET", "/api/health"): "anyone",` and run it again: `test_every_route_has_an_access_rule` fails, naming `('GET', '/api/health')`. Then restore the line.

- [ ] **Step 3: Commit**

```bash
git add review/api/tests/test_access.py
git commit -m "Check who may call each review route"
```

---

### Task 9: The contract check

**Files:**
- Test: `review/api/tests/test_contract.py`

**Interfaces:**
- Consumes: `review/contract/openapi.yaml`, the `app` fixture.
- Produces: a check that runs in every later part: each route the API has must be in the contract, with the same success status and the same field names in its request and response bodies.

- [ ] **Step 1: Write the test**

`review/api/tests/test_contract.py`:

```python
"""The API against review/contract/openapi.yaml, which the web app is built from (design, Section 12).
It compares what both sides must agree on: paths, methods, the success status, and the field names of bodies."""

from pathlib import Path

import yaml

CONTRACT = yaml.safe_load((Path(__file__).resolve().parents[2] / "contract" / "openapi.yaml").read_text(encoding="utf-8"))
METHODS = {"get", "post", "put", "patch", "delete"}


def operations(document):
    return {
        (method.upper(), path): operation
        for path, item in document["paths"].items()
        for method, operation in item.items()
        if method in METHODS
    }


def resolve(document, schema):
    while "$ref" in schema:
        schema = document["components"]["schemas"][schema["$ref"].rsplit("/", 1)[-1]]
    return schema


def shape(document, schema):
    """A schema reduced to the field names of its objects, recursively, and to which values are lists."""
    schema = resolve(document, schema)
    if "allOf" in schema:
        merged = {}
        for part in schema["allOf"]:
            merged.update(shape(document, part))
        return merged
    options = [o for o in schema.get("anyOf", []) + schema.get("oneOf", []) if resolve(document, o).get("type") != "null"]
    if len(options) == 1:
        return shape(document, options[0])
    if schema.get("type") == "array":
        return [shape(document, schema.get("items", {}))]
    if "properties" in schema:
        return {name: shape(document, field) for name, field in schema["properties"].items()}
    if "additionalProperties" in schema:
        return "map"
    return "value"


def body(document, content):
    for media_type in ("application/json", "multipart/form-data"):
        schema = content.get(media_type, {}).get("schema")
        if schema:  # an empty schema says nothing to compare, as for a file
            return shape(document, schema)
    return None


def success(document, operation):
    code = min(code for code in operation["responses"] if code.startswith("2"))
    return code, body(document, operation["responses"][code].get("content", {}))


def request(document, operation):
    return body(document, operation.get("requestBody", {}).get("content", {}))


def test_every_route_is_in_the_contract(app):
    assert set(operations(app.openapi())) - set(operations(CONTRACT)) == set()


def test_every_route_matches_the_contract(app):
    ours, theirs = app.openapi(), operations(CONTRACT)
    mismatches = {}
    for key, operation in operations(ours).items():
        if key not in theirs:
            continue  # reported by the test above
        if success(ours, operation) != success(CONTRACT, theirs[key]):
            mismatches[key + ("response",)] = (success(ours, operation), success(CONTRACT, theirs[key]))
        if request(ours, operation) != request(CONTRACT, theirs[key]):
            mismatches[key + ("request",)] = (request(ours, operation), request(CONTRACT, theirs[key]))
    assert mismatches == {}
```

- [ ] **Step 2: Run it**

Run: `scripts/server.sh sync && scripts/server.sh review-test tests/test_contract.py -q`
Expected: `2 passed`. To see that it guards anything, rename `full_name` to `name` in `Account` (`accounts/schemas.py`) and run it again: `test_every_route_matches_the_contract` fails for `POST /api/auth/login` and `GET /api/auth/me`, showing both shapes. Then restore the name.

- [ ] **Step 3: Commit**

```bash
git add review/api/tests/test_contract.py
git commit -m "Check the review API against its contract"
```

---

### Task 10: The accounts command

**Files:**
- Create: `review/api/src/tvd_review/cli.py`
- Create: `review/config/accounts.example.yaml`
- Test: `review/api/tests/test_cli.py`

**Interfaces:**
- Consumes: `Settings` (Task 1), `make_engine`, `make_session_factory` (Task 2), `Role` (Task 2), `Argon2PasswordHasher` (Task 3), `create_account`, `find_account` (Task 4).
- Produces: `python -m tvd_review.cli create-accounts <file.yaml>`, and in code `main(argv: list[str] | None = None) -> int` (0 when done, 2 for a file that is not valid), `create_accounts(db: Session, hasher: PasswordHasher, entries: list[AccountEntry]) -> list[str]` (one report line per entry: `created <username> (<role>)` or `skipped <username>: already exists`). Later parts add their commands as further sub-commands.

- [ ] **Step 1: Write the failing test**

`review/api/tests/test_cli.py`:

```python
from tvd_review.accounts.service import authenticate
from tvd_review.cli import main

ACCOUNTS = """\
accounts:
  - username: truongphong
    password: mat-khau-truong-phong
    full_name: Nguyễn Văn A
    title: Trưởng phòng
    unit: Phòng CSGT (giả lập)
    role: authority
  - username: canbo
    password: mat-khau-can-bo
    full_name: Trần Thị B
    title: Cán bộ
    unit: Phòng CSGT (giả lập)
    role: officer
"""


def write(tmp_path, text):
    path = tmp_path / "accounts.yaml"
    path.write_text(text, encoding="utf-8")
    return path


def test_create_accounts_creates_each_account_once(settings, monkeypatch, tmp_path, capsys, db, hasher):
    monkeypatch.setenv("REVIEW_DATABASE_URL", settings.database_url)
    path = write(tmp_path, ACCOUNTS)
    assert main(["create-accounts", str(path)]) == 0
    assert main(["create-accounts", str(path)]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "created truongphong (authority)",
        "created canbo (officer)",
        "skipped truongphong: already exists",
        "skipped canbo: already exists",
    ]
    assert authenticate(db, hasher, "canbo", "mat-khau-can-bo") is not None


def test_a_username_twice_in_the_file_is_created_once(settings, monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("REVIEW_DATABASE_URL", settings.database_url)
    path = write(tmp_path, ACCOUNTS.replace("username: canbo", "username: truongphong"))
    assert main(["create-accounts", str(path)]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "created truongphong (authority)",
        "skipped truongphong: already exists",
    ]


def test_a_wrong_file_is_refused_with_its_reason(settings, monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("REVIEW_DATABASE_URL", settings.database_url)
    path = write(tmp_path, ACCOUNTS.replace("role: officer", "role: admin"))
    assert main(["create-accounts", str(path)]) == 2
    error = capsys.readouterr().err
    assert str(path) in error and "role" in error
```

- [ ] **Step 2: Run it to see it fail**

Run: `scripts/server.sh sync && scripts/server.sh review-test tests/test_cli.py -q`
Expected: `ModuleNotFoundError: No module named 'tvd_review.cli'`

- [ ] **Step 3: Write `review/api/src/tvd_review/cli.py`**

```python
"""The API's commands. ``python -m tvd_review.cli create-accounts review/local/accounts.yaml`` creates the accounts of
a YAML file (the shape: review/config/accounts.example.yaml). The database is REVIEW_DATABASE_URL's."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy.orm import Session

from tvd_review.accounts.models import Role
from tvd_review.accounts.passwords import Argon2PasswordHasher, PasswordHasher
from tvd_review.accounts.service import create_account, find_account
from tvd_review.db import make_engine, make_session_factory
from tvd_review.settings import Settings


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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m tvd_review.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    accounts = commands.add_parser("create-accounts", help="create the accounts of a YAML file; existing usernames are skipped")
    accounts.add_argument("file", type=Path)
    args = parser.parse_args(argv)

    try:
        entries = AccountsFile.model_validate(yaml.safe_load(args.file.read_text(encoding="utf-8"))).accounts
    except (OSError, yaml.YAMLError, ValidationError) as error:
        print(f"{args.file}: {error}", file=sys.stderr)
        return 2
    engine = make_engine(Settings().database_url)
    try:
        with make_session_factory(engine)() as db:
            for line in create_accounts(db, Argon2PasswordHasher(), entries):
                print(line)
    finally:
        engine.dispose()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 4: Write `review/config/accounts.example.yaml`**

```yaml
# The shape of the accounts file. Copy it to review/local/accounts.yaml (git-ignored), set real passwords
# (8 characters at least), then: python -m tvd_review.cli create-accounts review/local/accounts.yaml
# Everyone here is fictitious: the app is a demo.
accounts:
  - username: truongphong
    password: doi-mat-khau-nay
    full_name: Nguyễn Văn An
    title: Trưởng phòng Cảnh sát giao thông
    unit: Phòng Cảnh sát giao thông – Công an tỉnh Demo
    role: authority          # người có thẩm quyền: reviews and issues decisions
  - username: canbo
    password: doi-mat-khau-nay
    full_name: Trần Thị Bình
    title: Cán bộ
    unit: Phòng Cảnh sát giao thông – Công an tỉnh Demo
    role: officer            # cán bộ cấp dưới: views only
```

- [ ] **Step 5: Run the tests to see them pass**

Run: `scripts/server.sh sync && scripts/server.sh review-test -q`
Expected: `45 passed`

- [ ] **Step 6: Commit**

```bash
git add review/api/src/tvd_review/cli.py review/config/accounts.example.yaml review/api/tests/test_cli.py
git commit -m "Create review accounts from a YAML file"
```

---

### Task 11: Run it for real on the server

**Files:** none (a check of Tasks 0 to 10 together).

**Interfaces:**
- Consumes: everything above.
- Produces: a database `review` in the `tvd-review-testdb` container, migrated, with the example accounts, which Part 7 builds on; nothing left running.

- [ ] **Step 1: Create and migrate a database for the API**

```bash
scripts/server.sh sync
scripts/server.sh run "docker exec tvd-review-testdb createdb -U postgres review"
scripts/server.sh review "REVIEW_DATABASE_URL=postgresql+psycopg://postgres:\$(cat review/local/test-db.password)@127.0.0.1:55432/review alembic -c review/api/alembic.ini upgrade head"
```

Expected, after Alembic's two context lines:
```
INFO  [alembic.runtime.migration] Running upgrade  -> 0001, Accounts and login sessions (Part 6).
```

- [ ] **Step 2: Create the accounts**

`review/local/` is never synced, so make the file on the server from the example. Before a real demo, change its passwords there.

```bash
scripts/server.sh run "mkdir -p review/local && cp review/config/accounts.example.yaml review/local/accounts.yaml"
scripts/server.sh review "REVIEW_DATABASE_URL=postgresql+psycopg://postgres:\$(cat review/local/test-db.password)@127.0.0.1:55432/review python -m tvd_review.cli create-accounts review/local/accounts.yaml"
```

Expected:
```
created truongphong (authority)
created canbo (officer)
```

- [ ] **Step 3: Start the API and call it**

```bash
scripts/server.sh review "mkdir -p outputs/review-dev && (REVIEW_DATABASE_URL=postgresql+psycopg://postgres:\$(cat review/local/test-db.password)@127.0.0.1:55432/review nohup uvicorn --factory tvd_review.main:build --host 127.0.0.1 --port 8051 < /dev/null > outputs/review-dev/api.log 2>&1 & echo \$! > outputs/review-dev/api.pid)"
scripts/server.sh run "sleep 3; curl -s localhost:8051/api/health; echo"
scripts/server.sh run "curl -s -c outputs/review-dev/cookies.txt -H 'Content-Type: application/json' -d '{\"username\": \"truongphong\", \"password\": \"doi-mat-khau-nay\"}' localhost:8051/api/auth/login; echo"
scripts/server.sh run "curl -s -b outputs/review-dev/cookies.txt localhost:8051/api/auth/me; echo"
scripts/server.sh run "curl -s -o /dev/null -w '%{http_code}\n' localhost:8051/api/docs"
```

Expected, line by line:
```
{"status":"ok","checks":{"database":"ok"}}
{"id":1,"username":"truongphong","full_name":"Nguyễn Văn An","title":"Trưởng phòng Cảnh sát giao thông","unit":"Phòng Cảnh sát giao thông – Công an tỉnh Demo","role":"authority"}
{"id":1,"username":"truongphong","full_name":"Nguyễn Văn An","title":"Trưởng phòng Cảnh sát giao thông","unit":"Phòng Cảnh sát giao thông – Công an tỉnh Demo","role":"authority"}
200
```

To read the OpenAPI page from this machine: `ssh -L 8051:127.0.0.1:8051 20.0.14.182`, then open `http://localhost:8051/api/docs`.

- [ ] **Step 4: Stop the API**

Only this process is stopped, by its saved id: the server is shared.

```bash
scripts/server.sh run "kill \$(cat outputs/review-dev/api.pid) && rm outputs/review-dev/api.pid outputs/review-dev/cookies.txt"
scripts/server.sh run "curl -s -o /dev/null -w '%{http_code}\n' localhost:8051/api/health || true"
```

Expected: `000` (nothing answers any more).

- [ ] **Step 5: Run the whole suite once more, then merge**

Run: `scripts/server.sh review-test -q`
Expected: `45 passed`

```bash
git switch main
git merge --ff-only review/part-6
git branch -d review/part-6
```

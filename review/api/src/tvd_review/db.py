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

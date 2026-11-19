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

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

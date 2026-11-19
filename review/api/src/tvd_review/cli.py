"""The API's commands. The database is REVIEW_DATABASE_URL's.

    python -m tvd_review.cli create-accounts review/local/accounts.yaml   (the shape: review/config/accounts.example.yaml)
    python -m tvd_review.cli load-cameras review/config/cameras.yaml
    python -m tvd_review.cli load-fine-rules review/config/fine_rules.yaml
    python -m tvd_review.cli export-recording <job id> <video> [--to review/local/recordings]   (no database needed)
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
from tvd_review.detection.client import DetectionError, JobGone, Refused
from tvd_review.detection.export import export_recording
from tvd_review.detection.http import HttpDetectionClient
from tvd_review.decisions.rules import FineRulesFile, load_fine_rules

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
    fine_rules = commands.add_parser("load-fine-rules", help="load the fine rules and the legal bases of a YAML file")
    fine_rules.add_argument("file", type=Path)
    export = commands.add_parser("export-recording", help="save a finished job of the detection service for the recorded client")
    export.add_argument("job_id")
    export.add_argument("video", type=Path, help="the video the job was made from")
    export.add_argument("--to", type=Path, default=Path("review/local/recordings"))
    export.add_argument("--detection-url", default="http://127.0.0.1:8040")
    args = parser.parse_args(argv)
    if args.command == "export-recording":
        try:
            folder = export_recording(HttpDetectionClient(args.detection_url), args.job_id, args.video, args.to)
        except (DetectionError, JobGone, Refused, ValueError, OSError) as error:
            print(f"export-recording: {error}", file=sys.stderr)
            return 2
        files = sum(1 for path in folder.rglob("*") if path.is_file())
        print(f"saved {folder} ({files} files)")
        return 0

    if args.command == "create-accounts":
        accounts_file = read_file(args.file, AccountsFile)
        if accounts_file is None:
            return 2
        return with_database(lambda db: create_accounts(db, Argon2PasswordHasher(), accounts_file.accounts))
    if args.command == "load-fine-rules":
        rules_file = read_file(args.file, FineRulesFile)
        if rules_file is None:
            return 2
        return with_database(lambda db: load_fine_rules(db, rules_file))
    cameras_file = read_file(args.file, CamerasFile)
    if cameras_file is None:
        return 2
    return with_database(lambda db: load_cameras(db, cameras_file.cameras))


if __name__ == "__main__":
    raise SystemExit(main())

"""The API's settings, read from environment variables named ``REVIEW_<FIELD>``, or from an ``.env`` file in the
folder the API starts from. They are checked when the API starts: a missing or wrong value stops it with a message."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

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

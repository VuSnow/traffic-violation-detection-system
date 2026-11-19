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

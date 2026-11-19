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


class AccountRef(BaseModel):
    """Who did something, as other bodies name an account."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str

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

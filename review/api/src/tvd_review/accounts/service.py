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

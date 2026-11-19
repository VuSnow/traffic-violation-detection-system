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

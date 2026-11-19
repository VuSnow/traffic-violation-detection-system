"""POST /api/auth/login, POST /api/auth/logout and GET /api/auth/me."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request, Response, status

from tvd_review.accounts.models import User
from tvd_review.accounts.schemas import Account, LoginRequest
from tvd_review.accounts.service import authenticate
from tvd_review.accounts.sessions import SessionStore
from tvd_review.dependencies import CurrentUser, Db
from tvd_review.schemas import ErrorMessage

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login", response_model=Account, responses={401: {"model": ErrorMessage}})
def login(body: LoginRequest, request: Request, response: Response, db: Db) -> User:
    state = request.app.state
    user = authenticate(db, state.hasher, body.username, body.password)
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong username or password")
    token = SessionStore(db, state.settings.session_hours, state.clock).open(user)
    db.commit()
    response.set_cookie(
        state.settings.cookie_name, token, max_age=round(state.settings.session_hours * 3600), path="/",
        httponly=True, samesite="strict", secure=state.settings.cookie_secure,
    )
    return user


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(request: Request, response: Response, db: Db) -> None:
    """Ends the session of the cookie, if there is one, and clears the cookie. Always 204."""
    state = request.app.state
    token = request.cookies.get(state.settings.cookie_name)
    if token:
        SessionStore(db, state.settings.session_hours, state.clock).close(token)
        db.commit()
    response.delete_cookie(
        state.settings.cookie_name, path="/", httponly=True, samesite="strict", secure=state.settings.cookie_secure
    )


@router.get("/me", response_model=Account, responses={401: {"model": ErrorMessage}})
def me(user: CurrentUser) -> User:
    return user

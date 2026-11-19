from sqlalchemy import func, select

from tvd_review.accounts.models import LoginSession
from tvd_review.accounts.sessions import SessionStore, hash_token


def test_an_open_session_finds_its_user(db, make_account, clock):
    user = make_account()
    store = SessionStore(db, hours=8, now=clock)
    token = store.open(user)
    db.commit()
    found = store.user_of(token)
    assert found is not None and found.id == user.id


def test_only_the_hash_of_the_token_is_stored(db, make_account, clock):
    token = SessionStore(db, hours=8, now=clock).open(make_account())
    db.commit()
    stored = db.scalars(select(LoginSession)).one()
    assert stored.token_hash == hash_token(token)
    assert len(stored.token_hash) == 64 and token not in stored.token_hash


def test_a_session_lasts_the_configured_hours(db, make_account, clock):
    store = SessionStore(db, hours=8, now=clock)
    token = store.open(make_account())
    db.commit()
    clock.advance(hours=7, minutes=59)
    assert store.user_of(token) is not None
    clock.advance(minutes=1)
    assert store.user_of(token) is None


def test_a_closed_session_finds_no_one(db, make_account, clock):
    store = SessionStore(db, hours=8, now=clock)
    token = store.open(make_account())
    store.close(token)
    db.commit()
    assert store.user_of(token) is None


def test_an_unknown_token_finds_no_one(db, clock):
    assert SessionStore(db, hours=8, now=clock).user_of("khong-ton-tai") is None


def test_opening_a_session_removes_the_expired_ones(db, make_account, clock):
    user = make_account()
    store = SessionStore(db, hours=8, now=clock)
    store.open(user)
    clock.advance(hours=9)
    store.open(user)
    db.commit()
    assert db.scalar(select(func.count()).select_from(LoginSession)) == 1


def test_two_sessions_of_one_account_are_independent(db, make_account, clock):
    user = make_account()
    store = SessionStore(db, hours=8, now=clock)
    first, second = store.open(user), store.open(user)
    store.close(first)
    db.commit()
    assert store.user_of(first) is None
    assert store.user_of(second) is not None


def test_deleting_an_account_ends_its_sessions(db, make_account, clock):
    user = make_account()
    store = SessionStore(db, hours=8, now=clock)
    token = store.open(user)
    db.commit()
    db.delete(user)
    db.commit()
    db.expire_all()  # forget what this session remembers, and ask the database
    assert store.user_of(token) is None

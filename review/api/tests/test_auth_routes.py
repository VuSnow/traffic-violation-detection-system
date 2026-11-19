from tvd_review.accounts.models import Role


def test_logging_in_returns_the_account_and_sets_a_safe_cookie(client, make_account):
    make_account(Role.AUTHORITY, username="truongphong")
    response = client.post("/api/auth/login", json={"username": "truongphong", "password": "mat-khau-thu-nghiem"})
    assert response.status_code == 200
    assert response.json() == {
        "id": 1, "username": "truongphong", "full_name": "Nguyễn Văn Thử", "title": "Trưởng phòng",
        "unit": "Phòng CSGT (giả lập)", "role": "authority",
    }
    cookie = response.headers["set-cookie"].lower()
    assert cookie.startswith("tvd_session=")
    for attribute in ("httponly", "samesite=strict", "max-age=28800", "path=/"):
        assert attribute in cookie


def test_a_wrong_password_is_refused_without_a_cookie(client, make_account):
    make_account(username="canbo")
    response = client.post("/api/auth/login", json={"username": "canbo", "password": "mat-khau-sai"})
    assert response.status_code == 401
    assert response.json() == {"detail": "Wrong username or password"}
    assert "set-cookie" not in response.headers


def test_an_empty_username_is_invalid(client):
    response = client.post("/api/auth/login", json={"username": "", "password": "x"})
    assert response.status_code == 422


def test_spaces_around_the_username_are_ignored(client, make_account):
    make_account(username="canbo")
    response = client.post("/api/auth/login", json={"username": "  canbo ", "password": "mat-khau-thu-nghiem"})
    assert response.status_code == 200


def test_a_huge_password_is_refused_before_hashing(client, make_account):
    make_account(username="canbo")
    response = client.post("/api/auth/login", json={"username": "canbo", "password": "x" * 257})
    assert response.status_code == 422


def test_me_answers_with_the_logged_in_account(client, make_account, log_in):
    make_account(username="canbo")
    log_in("canbo")
    response = client.get("/api/auth/me")
    assert response.status_code == 200
    assert response.json()["username"] == "canbo"
    assert response.json()["role"] == "officer"


def test_me_without_a_session_is_refused(client):
    response = client.get("/api/auth/me")
    assert response.status_code == 401
    assert response.json() == {"detail": "Not logged in, or the session has expired"}


def test_logging_out_ends_the_session_even_for_a_copied_cookie(client, make_account, log_in):
    make_account(username="canbo")
    log_in("canbo")
    token = client.cookies.get("tvd_session")
    response = client.post("/api/auth/logout")
    assert response.status_code == 204
    assert client.get("/api/auth/me", headers={"Cookie": f"tvd_session={token}"}).status_code == 401


def test_a_session_expires_after_eight_hours(client, make_account, log_in, clock):
    make_account(username="canbo")
    log_in("canbo")
    clock.advance(hours=8)
    assert client.get("/api/auth/me").status_code == 401

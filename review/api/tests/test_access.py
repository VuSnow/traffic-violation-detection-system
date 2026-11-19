"""Who may call each route, checked against the API itself: a role hidden only in the web app is not enough
(design, Section 2). Each part adds a row for each route it adds."""

import re

from tvd_review.accounts.models import Role
from tvd_review.dependencies import Authority

ACCESS = {
    ("POST", "/api/auth/login"): "anyone",
    ("POST", "/api/auth/logout"): "anyone",
    ("GET", "/api/auth/me"): "logged_in",
    ("GET", "/api/health"): "anyone",
    ("GET", "/api/cameras"): "logged_in",
    ("POST", "/api/segments"): "authority_or_device",
    ("GET", "/api/segments"): "logged_in",
    ("GET", "/api/segments/{segment_id}"): "logged_in",
    ("GET", "/api/segments/{segment_id}/video"): "logged_in",
    ("GET", "/api/cases/{case_id}/files/{name}"): "logged_in",
    ("GET", "/api/fine-rules"): "authority",
    ("GET", "/api/cases"): "logged_in",
    ("GET", "/api/cases/{case_id}"): "logged_in",
    ("POST", "/api/cases/{case_id}/approve"): "authority",
    ("POST", "/api/cases/{case_id}/reject"): "authority",
    ("PUT", "/api/cases/{case_id}/plate"): "authority",
    ("GET", "/api/cases/{case_id}/events"): "logged_in",
    ("GET", "/api/cases/{case_id}/owner"): "authority",
    ("POST", "/api/cases/{case_id}/decision"): "authority",
    ("GET", "/api/decisions"): "authority",
    ("GET", "/api/decisions/{decision_id}"): "authority",
    ("GET", "/api/stats"): "logged_in",
}
PROTECTED = {"logged_in", "authority", "authority_or_device"}
AUTHORITY_ONLY = {"authority", "authority_or_device"}


def routes(app):
    """The API's routes, read from its OpenAPI document: FastAPI keeps included routers as private objects."""
    return {
        (method.upper(), path)
        for path, item in app.openapi()["paths"].items()
        for method in item
        if method in ("get", "post", "put", "patch", "delete")
    }


def call(client, method, path):
    """Any id will do: the role checks come before the route looks anything up, and before the body is read."""
    url = re.sub(r"\{[^}]+\}", "1", path)
    return client.request(method, url, json={} if method in ("POST", "PUT", "PATCH") else None)


def test_every_route_has_an_access_rule(app):
    assert routes(app) == set(ACCESS)


def test_protected_routes_refuse_a_caller_without_a_session(client):
    for (method, path), rule in ACCESS.items():
        if rule in PROTECTED:
            assert call(client, method, path).status_code == 401, (method, path)


def test_officers_pass_logged_in_routes_and_are_refused_authority_routes(client, make_account, log_in):
    make_account(Role.OFFICER, username="canbo")
    log_in("canbo")
    for (method, path), rule in ACCESS.items():
        if rule not in PROTECTED:
            continue  # "anyone" routes are not called: POST /api/auth/logout would end this very session
        status = call(client, method, path).status_code
        if rule in AUTHORITY_ONLY:
            assert status == 403, (method, path)
        elif rule == "logged_in":
            assert status not in (401, 403), (method, path)


def test_authorities_pass_every_role_check(client, make_account, log_in):
    make_account(Role.AUTHORITY, username="truongphong")
    log_in("truongphong")
    for (method, path), rule in ACCESS.items():
        if rule in PROTECTED:
            assert call(client, method, path).status_code not in (401, 403), (method, path)


def test_require_role_lets_through_only_the_named_roles(app, client, make_account, log_in):
    @app.get("/only-authority")
    def only_authority(user: Authority) -> dict[str, str]:
        return {"username": user.username}

    make_account(Role.OFFICER, username="canbo")
    make_account(Role.AUTHORITY, username="truongphong")
    assert client.get("/only-authority").status_code == 401
    log_in("canbo")
    assert client.get("/only-authority").status_code == 403
    log_in("truongphong")
    assert client.get("/only-authority").json() == {"username": "truongphong"}

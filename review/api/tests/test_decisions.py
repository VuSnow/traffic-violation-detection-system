from datetime import datetime, timezone

import pytest
from sqlalchemy import select

from tvd_review.accounts.models import Role
from tvd_review.registry.models import Owner


@pytest.fixture
def ready(make_case, make_vehicle, fine_rules):
    """An approved red-light case of a registered car."""
    make_vehicle("TEST1234", "car")
    return make_case(status="approved", plate="TEST1234", plate_source="ocr")


def issue(client, case, amount=19_000_000):
    return client.post(f"/api/cases/{case.id}/decision", json={"amount": amount})


def test_a_decision_copies_everything_it_says(client, logged_authority, ready, clock):
    response = issue(client, ready)
    assert response.status_code == 201
    decision = response.json()
    assert (decision["number"], decision["amount"], decision["amount_in_words"], decision["demo_notice"]) == (
        "1/QĐ-XPHC", 19_000_000, "Mười chín triệu đồng", "BẢN DEMO – KHÔNG CÓ GIÁ TRỊ PHÁP LÝ",
    )
    assert decision["issuer"] == {"full_name": "Nguyễn Văn Thử", "title": "Trưởng phòng", "unit": "Phòng CSGT (giả lập)"}
    assert (decision["owner"]["full_name"], decision["vehicle"]["plate"]) == ("Lê Văn Chủ", "TEST1234")
    violation = decision["violation"]
    assert (violation["case_id"], violation["location"], violation["plate"], violation["description"]) == (
        ready.id, "Ngã tư thử nghiệm", "TEST1234", "Không chấp hành hiệu lệnh của đèn tín hiệu giao thông",
    )
    assert decision["provision"] == "Điểm b khoản 9 Điều 6 Nghị định 168/2024/NĐ-CP"
    assert len(decision["legal_bases"]) == 3
    assert datetime.fromisoformat(decision["issued_at"]) == clock.now


def test_the_case_is_decided_and_its_history_says_so(client, logged_authority, ready):
    number = issue(client, ready).json()["number"]
    case = client.get(f"/api/cases/{ready.id}").json()
    assert (case["status"], case["decision"]["number"]) == ("decided", number)
    assert client.get(f"/api/cases/{ready.id}/events").json()[-1]["data"]["number"] == number


def test_a_case_is_decided_once(client, logged_authority, ready):
    assert issue(client, ready).status_code == 201
    assert issue(client, ready).status_code == 409


def test_an_amount_outside_the_range_is_refused(client, logged_authority, ready):
    response = issue(client, ready, amount=25_000_000)
    assert response.status_code == 422
    assert client.get(f"/api/cases/{ready.id}").json()["status"] == "approved"


def test_a_case_without_a_registered_owner_cannot_be_decided(client, logged_authority, make_case, fine_rules):
    assert issue(client, make_case(status="approved", plate="NOPLATE1")).status_code == 409


def test_numbers_start_again_each_year_in_vietnam(client, make_account, log_in, make_case, make_vehicle, fine_rules, clock):
    make_account(Role.AUTHORITY, username="truongphong")
    make_vehicle("TEST1234", "car")
    cases = [make_case(status="approved", plate="TEST1234") for _ in range(3)]
    clock.now = datetime(2026, 12, 31, 10, 0, tzinfo=timezone.utc)
    log_in("truongphong")
    assert [issue(client, case).json()["number"] for case in cases[:2]] == ["1/QĐ-XPHC", "2/QĐ-XPHC"]
    clock.now = datetime(2026, 12, 31, 17, 30, tzinfo=timezone.utc)  # 00:30 on 1 January 2027 in Vietnam
    assert issue(client, cases[2]).json()["number"] == "1/QĐ-XPHC"


def test_a_decision_keeps_what_it_said_when_the_register_changes(client, logged_authority, ready, db):
    decision_id = issue(client, ready).json()["id"]
    db.scalars(select(Owner)).one().full_name = "Tên Đã Đổi"
    db.commit()
    assert client.get(f"/api/decisions/{decision_id}").json()["owner"]["full_name"] == "Lê Văn Chủ"


def test_decisions_are_listed_newest_first(client, logged_authority, make_case, make_vehicle, fine_rules, clock):
    make_vehicle("TEST1234", "car")
    first, second = make_case(status="approved", plate="TEST1234"), make_case(status="approved", plate="TEST1234")
    issue(client, first)
    clock.advance(minutes=1)
    issue(client, second, amount=18_500_000)
    body = client.get("/api/decisions").json()
    assert body["total"] == 2
    assert [(d["number"], d["case_id"], d["owner_name"], d["plate"], d["violation_type"], d["amount"]) for d in body["items"]] == [
        ("2/QĐ-XPHC", second.id, "Lê Văn Chủ", "TEST1234", "red_light", 18_500_000),
        ("1/QĐ-XPHC", first.id, "Lê Văn Chủ", "TEST1234", "red_light", 19_000_000),
    ]


def test_an_officer_never_sees_a_cases_decision(client, make_account, log_in, ready):
    make_account(Role.AUTHORITY, username="truongphong")
    log_in("truongphong")
    assert issue(client, ready).status_code == 201
    make_account(username="canbo")
    log_in("canbo")
    assert client.get(f"/api/cases/{ready.id}").json()["decision"] is None
    issued = [event for event in client.get(f"/api/cases/{ready.id}/events").json() if event["kind"] == "decision_issued"]
    assert [event["data"] for event in issued] == [{}]  # who issued it and when, never its number or amount


def test_an_unknown_decision_is_not_found(client, logged_authority):
    assert client.get("/api/decisions/99").status_code == 404

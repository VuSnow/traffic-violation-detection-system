from datetime import datetime

from tvd_review.accounts.models import Role


def approve(client, case, plate="TEST1234", notes=None):
    return client.post(f"/api/cases/{case.id}/approve", json={"plate": plate, "notes": notes})


def reject(client, case, reason="Xe dừng đúng vạch"):
    return client.post(f"/api/cases/{case.id}/reject", json={"reason": reason})


def kinds(client, case):
    return [event["kind"] for event in client.get(f"/api/cases/{case.id}/events").json()]


def test_the_ocr_plate_typed_another_way_counts_as_the_ocrs(client, logged_authority, make_case, clock):
    case = make_case(ocr_text="TEST1234")
    body = approve(client, case, plate="test-12.34", notes="  Rõ biển  ").json()
    assert (body["status"], body["plate"], body["plate_source"], body["notes"]) == ("approved", "TEST1234", "ocr", "Rõ biển")
    assert body["reviewer"]["full_name"] == "Nguyễn Văn Thử"
    assert datetime.fromisoformat(body["reviewed_at"]) == clock.now


def test_a_plate_read_otherwise_is_the_reviewers(client, logged_authority, make_case):
    assert approve(client, make_case(), plate="TEST9999").json()["plate_source"] == "reviewer"


def test_an_uncertain_reading_is_never_the_ocrs(client, logged_authority, make_case):
    case = make_case(ocr_status="uncertain", ocr_text="TEST1234")
    assert approve(client, case, plate="TEST1234").json()["plate_source"] == "reviewer"


def test_a_second_approval_is_refused(client, logged_authority, make_case):
    case = make_case()
    assert approve(client, case).status_code == 200
    assert approve(client, case).status_code == 409
    assert kinds(client, case) == ["approved"]


def test_a_plate_too_short_is_refused_and_the_case_stays_pending(client, logged_authority, make_case):
    case = make_case()
    response = approve(client, case, plate="AB1")
    assert response.status_code == 422
    assert "5 to 12" in response.json()["detail"]
    assert client.get(f"/api/cases/{case.id}").json()["status"] == "pending"


def test_a_bicycle_can_only_be_rejected(client, logged_authority, make_case):
    case = make_case(vehicle_class="bicycle", ocr_status="no_plate_found", ocr_text=None)
    response = approve(client, case)
    assert response.status_code == 422
    assert "bicycle" in response.json()["detail"]


def test_a_rejection_needs_a_reason(client, logged_authority, make_case):
    assert reject(client, make_case(), reason="   ").status_code == 422


def test_a_rejection_deletes_the_evidence(client, logged_authority, make_case, settings):
    case = make_case()
    body = reject(client, case).json()
    assert (body["status"], body["reject_reason"], body["evidence"]["deleted"], body["thumbnail_url"]) == (
        "rejected", "Xe dừng đúng vạch", True, None,
    )
    assert not (settings.storage_dir / f"cases/{case.id}").exists()
    assert client.get(f"/api/cases/{case.id}/files/clip.mp4").status_code == 404


def test_an_approval_is_withdrawn_with_a_reason(client, logged_authority, make_case):
    case = make_case()
    approve(client, case)
    assert reject(client, case, reason="Xác nhận nhầm").json()["status"] == "rejected"
    events = client.get(f"/api/cases/{case.id}/events").json()
    assert [event["kind"] for event in events] == ["approved", "rejected"]
    assert events[1]["data"] == {"reason": "Xác nhận nhầm", "from_status": "approved"}


def test_a_decided_case_cannot_be_rejected(client, logged_authority, make_case):
    assert reject(client, make_case(status="decided", plate="TEST1234")).status_code == 409


def test_the_plate_is_corrected_only_while_approved(client, logged_authority, make_case):
    case = make_case()
    assert client.put(f"/api/cases/{case.id}/plate", json={"plate": "TEST5678"}).status_code == 409
    approve(client, case)
    body = client.put(f"/api/cases/{case.id}/plate", json={"plate": "test 5678"}).json()
    assert (body["plate"], body["plate_source"]) == ("TEST5678", "reviewer")
    assert client.get(f"/api/cases/{case.id}/events").json()[-1]["data"] == {"before": "TEST1234", "after": "TEST5678"}


def test_the_audit_trail_is_shown_to_an_officer_oldest_first(client, make_account, log_in, make_case, clock):
    case = make_case()
    make_account(Role.AUTHORITY, username="truongphong")
    log_in("truongphong")
    approve(client, case)
    clock.advance(minutes=5)
    client.put(f"/api/cases/{case.id}/plate", json={"plate": "TEST5678"})
    make_account(username="canbo")
    log_in("canbo")
    events = client.get(f"/api/cases/{case.id}/events").json()
    assert [(event["kind"], event["actor"]["full_name"]) for event in events] == [
        ("approved", "Nguyễn Văn Thử"), ("plate_changed", "Nguyễn Văn Thử"),
    ]

from datetime import datetime, timezone

from conftest import T0
from tvd_review.cameras.models import Camera
from tvd_review.segments.models import Segment


def at(hour, day=19):
    return datetime(2026, 11, day, hour, 0, tzinfo=timezone.utc)


def ids(response):
    return [case["id"] for case in response.json()["items"]]


def test_cases_are_listed_newest_first(client, logged_officer, make_case):
    old, new = make_case(trigger_at=at(7)), make_case(trigger_at=at(8))
    response = client.get("/api/cases")
    assert ids(response) == [new.id, old.id]
    assert response.json()["total"] == 2


def test_cases_are_filtered_by_status_and_violation(client, logged_officer, make_case):
    make_case()
    rejected = make_case(status="rejected")
    wrong_way = make_case(violation_type="wrong_way")
    assert ids(client.get("/api/cases", params={"status": "rejected"})) == [rejected.id]
    assert ids(client.get("/api/cases", params={"violation_type": "wrong_way"})) == [wrong_way.id]


def test_cases_are_filtered_by_camera(client, logged_officer, make_case, db):
    make_case()
    db.add(Camera(camera_id="cam-b", name="Camera B", location="Ngã tư B", active=True))
    segment = Segment(camera_id="cam-b", recorded_at=T0, original_filename="b.mp4", submitted_via="device", created_at=T0, state="done")
    db.add(segment)
    db.commit()
    other = make_case(segment_id=segment.id)
    assert ids(client.get("/api/cases", params={"camera_id": "cam-b"})) == [other.id]


def test_cases_are_filtered_by_their_day_in_vietnam(client, logged_officer, make_case):
    late = make_case(trigger_at=at(18))  # 01:00 on the 20th in Vietnam
    make_case(trigger_at=at(10))
    assert ids(client.get("/api/cases", params={"date_from": "2026-11-20", "date_to": "2026-11-20"})) == [late.id]


def test_cases_are_found_by_part_of_a_plate_typed_any_way(client, logged_officer, make_case):
    read = make_case(ocr_text="TEST1234")
    confirmed = make_case(ocr_status="unreadable", ocr_text=None, status="approved", plate="ABCD5678")
    assert ids(client.get("/api/cases", params={"q": "st-12"})) == [read.id]
    assert ids(client.get("/api/cases", params={"q": "cd 56"})) == [confirmed.id]


def test_cases_are_paged(client, logged_officer, make_case):
    for _ in range(3):
        make_case()
    body = client.get("/api/cases", params={"page": 2, "page_size": 2}).json()
    assert (body["total"], len(body["items"]), body["page"], body["page_size"]) == (3, 1, 2, 2)


def test_a_case_shows_its_evidence_and_its_review(client, logged_officer, make_case):
    case = make_case(needs_attention=["plate_uncertain"], signal_source="camera")
    body = client.get(f"/api/cases/{case.id}").json()
    files = f"/api/cases/{case.id}/files"
    assert body["evidence"] == {
        "deleted": False, "clip_url": f"{files}/clip.mp4", "plate_url": f"{files}/plate.png",
        "frames": [{"role": "before", "url": f"{files}/before.jpg"}, {"role": "entry", "url": f"{files}/entry.jpg"}, {"role": "after", "url": f"{files}/after.jpg"}],
    }
    assert (body["event_id"], body["signal_source"], body["needs_attention"], body["reviewer"], body["decision"]) == (
        case.event_id, "camera", ["plate_uncertain"], None, None,
    )
    assert "owner" not in body


def test_a_rejected_case_shows_its_evidence_deleted(client, logged_officer, make_case):
    case = make_case(status="rejected", reject_reason="Không vi phạm", evidence={"deleted": True})
    body = client.get(f"/api/cases/{case.id}").json()
    assert body["evidence"] == {"deleted": True, "clip_url": None, "frames": [], "plate_url": None}
    assert (body["thumbnail_url"], body["reject_reason"]) == (None, "Không vi phạm")


def test_an_unknown_case_is_not_found(client, logged_officer):
    assert client.get("/api/cases/99").status_code == 404

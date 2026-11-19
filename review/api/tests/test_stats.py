from datetime import datetime, timezone

from conftest import T0
from tvd_review.accounts.models import Role
from tvd_review.cameras.models import Camera
from tvd_review.segments.models import Segment


def figures(client):
    return client.get("/api/stats").json()


def test_cases_are_counted_by_status_type_and_camera(client, logged_officer, make_case, db):
    make_case()
    make_case(status="rejected", violation_type="wrong_way")
    db.add(Camera(camera_id="cam-b", name="Camera B", location="Ngã tư B", active=True))
    segment = Segment(camera_id="cam-b", recorded_at=T0, original_filename="b.mp4", submitted_via="device", created_at=T0, state="done")
    db.add(segment)
    db.commit()
    make_case(segment_id=segment.id, status="decided", plate="TEST1234")
    body = figures(client)
    assert body["cases_by_status"] == {"pending": 1, "approved": 0, "rejected": 1, "decided": 1}
    assert body["cases_by_type"] == {"red_light": 2, "wrong_way": 1}
    assert body["cases_by_camera"] == [
        {"camera_id": "cam-a", "camera_name": "Camera A", "count": 2}, {"camera_id": "cam-b", "camera_name": "Camera B", "count": 1},
    ]


def test_cases_are_counted_on_their_day_in_vietnam(client, logged_officer, make_case):
    make_case(trigger_at=datetime(2026, 11, 18, 18, 0, tzinfo=timezone.utc))  # 01:00 on the 19th in Vietnam
    make_case(trigger_at=datetime(2026, 11, 18, 10, 0, tzinfo=timezone.utc))  # 17:00 on the 18th
    make_case(trigger_at=datetime(2026, 11, 1, 10, 0, tzinfo=timezone.utc))  # older than 14 days
    days = figures(client)["cases_per_day"]
    assert len(days) == 14
    assert days[0] == {"date": "2026-11-06", "count": 0}
    assert days[-2:] == [{"date": "2026-11-18", "count": 1}, {"date": "2026-11-19", "count": 1}]


def test_segments_in_progress_are_counted(client, logged_officer, camera, db):
    for state in ("received", "processing", "done", "failed"):
        db.add(Segment(camera_id="cam-a", recorded_at=T0, original_filename="a.mp4", submitted_via="device", created_at=T0, state=state))
    db.commit()
    assert figures(client)["segments_in_progress"] == 2


def test_decision_figures_are_the_authoritys_only(client, make_account, log_in, make_case, make_vehicle, fine_rules):
    make_vehicle("TEST1234", "car")
    case = make_case(status="approved", plate="TEST1234")
    make_account(Role.AUTHORITY, username="truongphong")
    log_in("truongphong")
    client.post(f"/api/cases/{case.id}/decision", json={"amount": 19_000_000})
    assert figures(client)["decisions"] == {"count": 1, "total_amount": 19_000_000}
    make_account(username="canbo")
    log_in("canbo")
    assert figures(client)["decisions"] is None

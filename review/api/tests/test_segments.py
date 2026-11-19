from datetime import datetime, timedelta, timezone

import pytest

from tvd_review.cases.models import Case
from tvd_review.segments.models import Segment

T0 = datetime(2026, 11, 19, 7, 0, tzinfo=timezone.utc)


def add_segment(db, minutes, **fields):
    segment = Segment(
        camera_id="cam-a", recorded_at=T0, original_filename=f"s{minutes}.mp4", submitted_via="device",
        created_at=T0 + timedelta(minutes=minutes), **fields,
    )
    db.add(segment)
    db.commit()
    return segment


@pytest.fixture
def officer(make_account, log_in):
    make_account(username="canbo")
    log_in("canbo")


def test_segments_are_listed_newest_first(client, officer, camera, db):
    for minutes in (1, 3, 2):
        add_segment(db, minutes)
    body = client.get("/api/segments").json()
    assert [segment["original_filename"] for segment in body["items"]] == ["s3.mp4", "s2.mp4", "s1.mp4"]
    assert (body["total"], body["items"][0]["camera_name"]) == (3, "Camera A")


def test_segments_are_filtered_by_state_and_paged(client, officer, camera, db):
    for minutes in range(5):
        add_segment(db, minutes, state="done" if minutes % 2 else "received")
    body = client.get("/api/segments", params={"state": "received", "page": 2, "page_size": 2}).json()
    assert (body["total"], body["page"], body["page_size"]) == (3, 2, 2)
    assert [segment["original_filename"] for segment in body["items"]] == ["s0.mp4"]


def test_a_processing_segment_shows_its_stage_and_progress(client, officer, camera, db):
    add_segment(db, 1, state="processing", stage="tracking", frames_done=30, frames_total=120)
    segment = client.get("/api/segments").json()["items"][0]
    assert (segment["state"], segment["stage"], segment["progress"]) == ("processing", "tracking", 0.25)


def test_a_segment_page_lists_its_cases_with_their_thumbnails(client, officer, camera, db):
    segment = add_segment(db, 1, state="done", case_count=1)
    case = Case(
        segment_id=segment.id, event_id="evt-1", violation_type="red_light", vehicle_class="car", trigger_at=T0,
        why="Crossed the stop line", ocr_status="uncertain", ocr_text="TEST12", needs_attention=["plate_uncertain"], record={},
        evidence={"clip": "clip.mp4", "frames": [{"role": "before", "file": "before.jpg"}, {"role": "entry", "file": "entry.jpg"}], "plate": None},
    )
    db.add(case)
    db.commit()
    body = client.get(f"/api/segments/{segment.id}").json()
    assert body["case_count"] == 1
    summary = body["cases"][0]
    assert datetime.fromisoformat(summary.pop("trigger_at")) == T0
    assert summary == {
        "id": case.id, "segment_id": segment.id, "camera_id": "cam-a", "camera_name": "Camera A",
        "violation_type": "red_light", "vehicle_class": "car", "status": "pending", "plate": None,
        "ocr_status": "uncertain", "ocr_text": "TEST12", "needs_attention": ["plate_uncertain"],
        "thumbnail_url": f"/api/cases/{case.id}/files/entry.jpg",
    }


def test_an_unknown_segment_is_not_found(client, officer):
    assert client.get("/api/segments/99").status_code == 404


def test_the_original_video_is_served_in_parts_for_seeking(client, officer, camera, db, settings):
    segment = add_segment(db, 1, video_path="segments/x/s1.mp4")
    (settings.storage_dir / "segments/x").mkdir(parents=True)
    (settings.storage_dir / "segments/x/s1.mp4").write_bytes(b"0123456789")
    whole = client.get(f"/api/segments/{segment.id}/video")
    assert (whole.status_code, whole.content, whole.headers["content-type"]) == (200, b"0123456789", "video/mp4")
    part = client.get(f"/api/segments/{segment.id}/video", headers={"Range": "bytes=2-5"})
    assert (part.status_code, part.content) == (206, b"2345")

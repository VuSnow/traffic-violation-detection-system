from datetime import datetime, timezone

import pytest

from tvd_review.cases.models import Case
from tvd_review.segments.models import Segment

T0 = datetime(2026, 11, 19, 7, 0, tzinfo=timezone.utc)


@pytest.fixture
def stored_case(db, camera, settings):
    """A case with a clip and one image, as the worker leaves it."""
    segment = Segment(camera_id="cam-a", recorded_at=T0, original_filename="a.mp4", submitted_via="device", created_at=T0)
    db.add(segment)
    db.flush()
    case = Case(
        segment_id=segment.id, event_id="evt-1", violation_type="red_light", vehicle_class="car", trigger_at=T0,
        why="Crossed the stop line", ocr_status="read", ocr_text="TEST1234", record={},
        evidence={"clip": "clip.mp4", "frames": [{"role": "entry", "file": "entry.jpg"}], "plate": None},
    )
    db.add(case)
    db.commit()
    folder = settings.storage_dir / f"cases/{case.id}"
    folder.mkdir(parents=True)
    (folder / "clip.mp4").write_bytes(b"0123456789")
    (folder / "entry.jpg").write_bytes(b"jpeg bytes")
    return case


@pytest.fixture
def officer(make_account, log_in):
    make_account(username="canbo")
    log_in("canbo")


def test_an_evidence_image_is_served_with_its_type(client, officer, stored_case):
    response = client.get(f"/api/cases/{stored_case.id}/files/entry.jpg")
    assert (response.status_code, response.content, response.headers["content-type"]) == (200, b"jpeg bytes", "image/jpeg")


def test_the_clip_is_served_in_parts_for_seeking(client, officer, stored_case):
    response = client.get(f"/api/cases/{stored_case.id}/files/clip.mp4", headers={"Range": "bytes=0-3"})
    assert (response.status_code, response.content) == (206, b"0123")


def test_a_file_the_case_does_not_keep_is_not_found(client, officer, stored_case):
    assert client.get(f"/api/cases/{stored_case.id}/files/plate.png").status_code == 404


def test_the_files_of_an_unknown_case_are_not_found(client, officer):
    assert client.get("/api/cases/99/files/clip.mp4").status_code == 404

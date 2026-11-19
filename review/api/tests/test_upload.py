from datetime import datetime, timezone

from fastapi.testclient import TestClient

from fakes import CAMERA_KEY
from tvd_review.accounts.models import Role
from tvd_review.app import create_app

RECORDED_AT = "2026-11-19T14:30:00+07:00"


def upload(client, camera_id="cam-a", recorded_at=RECORDED_AT, content=b"video bytes", filename="cam-a.mp4", headers=None):
    return client.post(
        "/api/segments", files={"video": (filename, content, "video/mp4")},
        data={"camera_id": camera_id, "recorded_at": recorded_at}, headers=headers or {},
    )


def as_authority(make_account, log_in):
    make_account(Role.AUTHORITY, username="truongphong")
    log_in("truongphong")


def test_the_authority_uploads_a_segment_that_waits_for_the_worker(client, make_account, log_in, camera, settings):
    as_authority(make_account, log_in)
    response = upload(client)
    assert response.status_code == 202
    body = response.json()
    assert (body["state"], body["camera_name"], body["submitted_via"]) == ("received", "Camera A", "web")
    assert body["submitted_by"]["full_name"] == "Nguyễn Văn Thử"
    assert body["size_bytes"] == len(b"video bytes")
    assert datetime.fromisoformat(body["recorded_at"]) == datetime(2026, 11, 19, 7, 30, tzinfo=timezone.utc)
    assert (settings.storage_dir / f"segments/{body['id']}/cam-a.mp4").read_bytes() == b"video bytes"


def test_a_device_uploads_with_the_camera_key(client, camera):
    response = upload(client, headers={"X-Camera-Key": CAMERA_KEY})
    assert response.status_code == 202
    assert (response.json()["submitted_via"], response.json()["submitted_by"]) == ("device", None)


def test_a_wrong_camera_key_is_refused(client, camera):
    assert upload(client, headers={"X-Camera-Key": "khoa-sai-khoa-sai-khoa-sai"}).status_code == 401


def test_devices_are_refused_when_no_key_is_set(app, client, camera):
    app.state.settings = app.state.settings.model_copy(update={"camera_key": None})
    assert upload(client, headers={"X-Camera-Key": CAMERA_KEY}).status_code == 401


def test_an_unknown_camera_is_refused(client, make_account, log_in, camera):
    as_authority(make_account, log_in)
    response = upload(client, camera_id="cam-x")
    assert response.status_code == 422
    assert "cam-x" in response.json()["detail"]


def test_a_camera_the_detection_service_lacks_is_refused(client, make_account, log_in, camera, detection):
    detection.service_cameras = []
    as_authority(make_account, log_in)
    assert upload(client).status_code == 422


def test_a_segment_is_accepted_while_the_detection_service_is_down(client, make_account, log_in, camera, detection):
    detection.down = True
    as_authority(make_account, log_in)
    assert upload(client).status_code == 202


def test_a_time_without_its_zone_is_refused(client, make_account, log_in, camera):
    as_authority(make_account, log_in)
    response = upload(client, recorded_at="2026-11-19T14:30:00")
    assert response.status_code == 422
    assert "time zone" in response.json()["detail"]


def test_an_empty_upload_is_refused(client, make_account, log_in, camera):
    as_authority(make_account, log_in)
    response = upload(client, content=b"")
    assert response.status_code == 422
    assert "empty" in response.json()["detail"]


def test_an_upload_announced_over_the_limit_is_refused_before_it_is_read(settings, hasher, clock, detection, camera):
    small = settings.model_copy(update={"max_upload_mb": 1})
    with TestClient(create_app(small, hasher=hasher, clock=clock, detection=detection)) as client:
        response = upload(client, content=b"x" * (2 * 2**20), headers={"X-Camera-Key": CAMERA_KEY})
    assert response.status_code == 413


def test_a_file_name_with_folders_stays_in_the_segment_folder(client, camera, settings):
    response = upload(client, filename="../../evil.mp4", headers={"X-Camera-Key": CAMERA_KEY})
    assert response.status_code == 202
    assert (settings.storage_dir / f"segments/{response.json()['id']}/evil.mp4").is_file()
    assert not (settings.storage_dir.parent / "evil.mp4").exists()

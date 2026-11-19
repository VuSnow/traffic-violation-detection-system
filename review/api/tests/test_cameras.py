from pathlib import Path

import yaml

from tvd_review.cameras.loader import CameraEntry, CamerasFile, load_cameras
from tvd_review.cameras.models import Camera
from tvd_review.cli import main

CAMERAS = """\
cameras:
  - camera_id: cam-a
    name: Camera A
    location: Ngã tư A
  - camera_id: cam-b
    name: Camera B
    location: Ngã tư B
"""


def entry(camera_id, name):
    return CameraEntry(camera_id=camera_id, name=name, location=f"Ngã tư {name}")


def test_load_cameras_adds_updates_and_deactivates(db):
    assert load_cameras(db, [entry("cam-a", "A"), entry("cam-old", "Old")]) == ["added cam-a", "added cam-old"]
    assert load_cameras(db, [entry("cam-a", "Camera A")]) == ["updated cam-a", "deactivated cam-old"]
    db.expire_all()
    assert db.get(Camera, "cam-a").name == "Camera A"
    assert db.get(Camera, "cam-old").active is False


def test_the_load_cameras_command_reads_a_yaml_file(settings, monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("REVIEW_DATABASE_URL", settings.database_url)
    path = tmp_path / "cameras.yaml"
    path.write_text(CAMERAS, encoding="utf-8")
    assert main(["load-cameras", str(path)]) == 0
    assert capsys.readouterr().out.splitlines() == ["added cam-a", "added cam-b"]


def test_the_projects_cameras_file_names_the_services_cameras():
    path = Path(__file__).resolve().parents[2] / "config" / "cameras.yaml"
    cameras = CamerasFile.model_validate(yaml.safe_load(path.read_text(encoding="utf-8"))).cameras
    assert {camera.camera_id for camera in cameras} == {"rlr_occasions-C", "traffic_video_modified", "video-test"}


def test_cameras_show_what_the_detection_service_knows(client, make_account, log_in, camera, db):
    db.add(Camera(camera_id="cam-z", name="Camera Z", location="Ngã tư Z", active=True))
    db.commit()
    make_account(username="canbo")
    log_in("canbo")
    assert client.get("/api/cameras").json() == [
        {
            "camera_id": "cam-a", "name": "Camera A", "location": "Ngã tư thử nghiệm", "active": True,
            "in_detection": True, "rules": ["red_light"], "motion": "fixed", "frame_size": [1280, 720],
        },
        {
            "camera_id": "cam-z", "name": "Camera Z", "location": "Ngã tư Z", "active": True,
            "in_detection": False, "rules": [], "motion": None, "frame_size": None,
        },
    ]


def test_cameras_are_listed_while_the_detection_service_is_down(client, make_account, log_in, camera, detection):
    detection.down = True
    make_account(username="canbo")
    log_in("canbo")
    assert [camera["in_detection"] for camera in client.get("/api/cameras").json()] == [False]

from datetime import datetime, timezone

import httpx2
import pytest

from tvd_review.detection.client import DetectionError, JobGone, JobStatus, Refused, ServiceCamera
from tvd_review.detection.http import HttpDetectionClient

T0 = datetime(2026, 11, 19, 7, 0, tzinfo=timezone.utc)


def client_answering(handler):
    return HttpDetectionClient("http://detection:8040", transport=httpx2.MockTransport(handler))


def no_answer(request):
    raise httpx2.ConnectError("connection refused", request=request)


@pytest.fixture
def video(tmp_path):
    path = tmp_path / "a.mp4"
    path.write_bytes(b"video bytes")
    return path


def test_cameras_are_read_from_the_service():
    def handler(request):
        assert request.url.path == "/cameras"
        camera = {"camera_id": "cam-a", "frame_size": [1280, 720], "motion": "fixed", "moving": False, "rules": ["red_light"]}
        return httpx2.Response(200, json=[camera])

    assert client_answering(handler).cameras() == [ServiceCamera("cam-a", ["red_light"], "fixed", (1280, 720))]


def test_submit_sends_the_video_and_its_fields_and_returns_the_job_id(video):
    seen = {}

    def handler(request):
        seen["path"], seen["body"] = request.url.path, request.read()
        return httpx2.Response(202, json={"job_id": "20261119-070000-abc123", "state": "queued"})

    assert client_answering(handler).submit(video, "cam-a", T0) == "20261119-070000-abc123"
    assert seen["path"] == "/jobs"
    for part in (b"video bytes", b"cam-a", b"2026-11-19T07:00:00+00:00"):
        assert part in seen["body"]


def test_a_refusal_carries_the_services_reason(video):
    def handler(request):
        return httpx2.Response(422, json={"detail": "The video is 1920x1080 but camera cam-a is 1280x720"})

    with pytest.raises(Refused, match="1920x1080"):
        client_answering(handler).submit(video, "cam-a", T0)


def test_a_server_error_or_no_answer_means_try_again_later(video):
    with pytest.raises(DetectionError):
        client_answering(lambda request: httpx2.Response(503, json={"detail": "queue full"})).submit(video, "cam-a", T0)
    with pytest.raises(DetectionError):
        client_answering(no_answer).cameras()


def test_the_state_of_a_job_is_read():
    def handler(request):
        assert request.url.path == "/jobs/j1"
        return httpx2.Response(
            200, json={"job_id": "j1", "state": "running", "stage": "tracking", "frames_done": 40, "frames_total": 100, "failure": None}
        )

    assert client_answering(handler).job("j1") == JobStatus("running", "tracking", 40, 100, None)


def test_a_job_the_service_no_longer_has_is_gone():
    with pytest.raises(JobGone):
        client_answering(lambda request: httpx2.Response(404, json={"detail": "No job j1"})).job("j1")


def test_records_and_files_are_fetched(tmp_path):
    def handler(request):
        if request.url.path == "/jobs/j1/records":
            return httpx2.Response(200, json={"schema_version": 2, "events": [{"event_id": "evt-1"}]})
        assert request.url.path == "/jobs/j1/files/clips/evt-1.mp4"
        return httpx2.Response(200, content=b"clip bytes")

    client = client_answering(handler)
    assert client.records("j1") == [{"event_id": "evt-1"}]
    client.download("j1", "clips/evt-1.mp4", tmp_path / "cases/1/clip.mp4")
    assert (tmp_path / "cases/1/clip.mp4").read_bytes() == b"clip bytes"


def test_a_missing_file_is_gone_and_leaves_nothing(tmp_path):
    with pytest.raises(JobGone):
        client_answering(lambda request: httpx2.Response(404, json={"detail": "No such file"})).download(
            "j1", "clips/x.mp4", tmp_path / "clip.mp4"
        )
    assert not (tmp_path / "clip.mp4").exists()


@pytest.mark.parametrize(
    "status, body, expected",
    [
        (200, {"status": "ok", "problems": []}, "ok"),
        (200, {"status": "degraded", "problems": ["the plate models run on the CPU"]}, "degraded: the plate models run on the CPU"),
        (503, {"status": "failing", "problems": ["no worker runs"]}, "failing: no worker runs"),
    ],
)
def test_health_reports_the_services_status(status, body, expected):
    assert client_answering(lambda request: httpx2.Response(status, json=body)).health() == expected


def test_health_says_when_the_service_does_not_answer():
    assert client_answering(no_answer).health() == "unreachable: ConnectError"

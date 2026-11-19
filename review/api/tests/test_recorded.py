from datetime import datetime, timezone

import pytest

from fakes import FakeDetectionClient, make_record
from tvd_review.cli import main
from tvd_review.detection.client import JobGone, JobStatus, Refused
from tvd_review.detection.export import export_recording
from tvd_review.detection.recorded import RecordedDetectionClient, file_sha256

T0 = datetime(2026, 11, 19, 7, 0, tzinfo=timezone.utc)


@pytest.fixture
def video(tmp_path):
    path = tmp_path / "cam-a.mp4"
    path.write_bytes(b"the video")
    return path


@pytest.fixture
def service(video):
    """The detection service after job1 on ``video``: one record, with its files."""
    detection = FakeDetectionClient()
    job_id = detection.submit(video, "cam-a", T0)
    record, files = make_record(job_id, 7)
    detection.finish(job_id, [record], files)
    return detection


@pytest.fixture
def recordings(tmp_path, service, video):
    export_recording(service, "job1", video, tmp_path / "recordings")
    return tmp_path / "recordings"


def test_export_saves_the_records_their_files_and_the_cameras(tmp_path, service, video):
    folder = export_recording(service, "job1", video, tmp_path / "recordings")
    assert folder.name == file_sha256(video)
    name = "evt-job1-red_light-f00100-t7"
    assert sorted(path.relative_to(folder).as_posix() for path in folder.rglob("*") if path.is_file()) == [
        f"clips/{name}.mp4", f"evidence/{name}_after.jpg", f"evidence/{name}_before.jpg", f"evidence/{name}_entry.jpg",
        f"plates/{name}_f00100.png", "recording.json", "records.json",
    ]


def test_export_refuses_a_job_that_is_not_done(tmp_path, service, video):
    service.jobs["job1"] = JobStatus("running", "tracking", 10, 100)
    with pytest.raises(ValueError, match="running"):
        export_recording(service, "job1", video, tmp_path / "recordings")


def test_a_video_without_a_recording_is_refused(tmp_path, video):
    with pytest.raises(Refused, match="No recording"):
        RecordedDetectionClient(tmp_path / "recordings").submit(video, "cam-a", T0)


def test_a_recording_replays_its_progress_then_its_results(tmp_path, recordings, video, service):
    now = [1000.0]
    client = RecordedDetectionClient(recordings, replay_seconds=20, clock=lambda: now[0])
    job_id = client.submit(video, "cam-a", T0)
    assert client.job(job_id).state == "running"
    now[0] += 10
    assert client.job(job_id).frames_done == 50
    now[0] += 10
    assert client.job(job_id).state == "done"
    record = client.records(job_id)[0]
    assert record["event_id"] == f"evt-{job_id}-red_light-f00100-t7"  # each replay is a job of its own
    client.download(job_id, record["evidence"]["clip"], tmp_path / "clip.mp4")
    assert (tmp_path / "clip.mp4").read_bytes() == b"clip evt-job1-red_light-f00100-t7"
    assert client.cameras() == service.service_cameras


def test_a_replay_goes_on_after_the_worker_restarts(recordings, video):
    job_id = RecordedDetectionClient(recordings, clock=lambda: 1000.0).submit(video, "cam-a", T0)
    assert RecordedDetectionClient(recordings, clock=lambda: 1100.0).job(job_id).state == "done"


def test_a_file_outside_the_recording_is_refused(tmp_path, recordings, video):
    client = RecordedDetectionClient(recordings)
    job_id = client.submit(video, "cam-a", T0)
    with pytest.raises(JobGone):
        client.download(job_id, "../../cam-a.mp4", tmp_path / "copy.mp4")


def test_the_export_command_says_why_it_cannot_export(tmp_path, video, capsys):
    arguments = ["export-recording", "job1", str(video), "--to", str(tmp_path / "recordings"), "--detection-url", "http://127.0.0.1:1"]
    assert main(arguments) == 2
    assert capsys.readouterr().err.startswith("export-recording: ")

from datetime import datetime, timezone

import pytest

from tvd_review.db import make_session_factory
from tvd_review.detection.client import JobStatus
from tvd_review.segments.models import Segment
from tvd_review.storage import Storage
from tvd_review.worker import Worker

T0 = datetime(2026, 11, 19, 7, 0, tzinfo=timezone.utc)


@pytest.fixture
def storage(settings):
    return Storage(settings.storage_dir)


@pytest.fixture
def worker(engine, detection, storage, clock):
    return Worker(make_session_factory(engine), detection, storage, clock)


def received(db, storage, content=b"video"):
    """A segment as POST /api/segments leaves it."""
    segment = Segment(camera_id="cam-a", recorded_at=T0, original_filename="a.mp4", submitted_via="device", created_at=T0)
    db.add(segment)
    db.flush()
    segment.video_path = storage.segment_video(segment.id, "a.mp4")
    path = storage.path(segment.video_path)
    path.parent.mkdir(parents=True)
    path.write_bytes(content)
    db.commit()
    return segment.id


def reloaded(db, segment_id):
    db.expire_all()
    return db.get(Segment, segment_id)


def test_a_received_segment_is_submitted_and_queued(worker, detection, db, storage, camera):
    segment_id = received(db, storage, b"the video")
    worker.run_once()
    segment = reloaded(db, segment_id)
    assert (segment.state, segment.service_job_id) == ("queued", "job1")
    assert (detection.submitted[0]["video"], detection.submitted[0]["recorded_at"]) == (b"the video", T0)


def test_a_refused_segment_fails_with_the_services_reason(worker, detection, db, storage, camera, clock):
    detection.refusal = "The video is 1920x1080 but camera cam-a is 1280x720"
    segment_id = received(db, storage)
    worker.run_once()
    segment = reloaded(db, segment_id)
    assert (segment.state, segment.failure, segment.finished_at) == ("failed", detection.refusal, clock.now)


def test_a_segment_waits_while_the_service_is_down(worker, detection, db, storage, camera):
    detection.down = True
    segment_id = received(db, storage)
    worker.run_once()
    assert reloaded(db, segment_id).state == "received"
    detection.down = False
    worker.run_once()
    assert reloaded(db, segment_id).state == "queued"


def test_the_progress_of_a_running_job_is_followed(worker, detection, db, storage, camera):
    segment_id = received(db, storage)
    worker.run_once()
    detection.jobs["job1"] = JobStatus("running", "tracking", 30, 120)
    worker.run_once()
    segment = reloaded(db, segment_id)
    assert (segment.state, segment.stage, segment.frames_done, segment.frames_total) == ("processing", "tracking", 30, 120)


def test_a_failed_job_fails_the_segment(worker, detection, db, storage, camera):
    segment_id = received(db, storage)
    worker.run_once()
    detection.jobs["job1"] = JobStatus("failed", failure="Could not read frame 12")
    worker.run_once()
    assert (reloaded(db, segment_id).state, reloaded(db, segment_id).failure) == ("failed", "Could not read frame 12")


def test_a_job_the_service_deleted_fails_the_segment(worker, detection, db, storage, camera):
    segment_id = received(db, storage)
    worker.run_once()
    detection.forget("job1")
    worker.run_once()
    segment = reloaded(db, segment_id)
    assert segment.state == "failed"
    assert "no longer has job job1" in segment.failure

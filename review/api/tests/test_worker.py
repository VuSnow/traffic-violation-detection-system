import threading
from datetime import datetime, timezone

import pytest
from sqlalchemy import func, select

from fakes import make_record
from tvd_review.cases.models import Case
from tvd_review.cases.records import case_from_record
from tvd_review.db import make_session_factory
from tvd_review.detection.client import JobStatus
from tvd_review.segments.models import Segment
from tvd_review.storage import Storage
from tvd_review.worker import Worker, run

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


def finish(detection, job_id, *tracks):
    """The service finishes ``job_id`` with one record per track, and has their files."""
    records, files = [], {}
    for track in tracks:
        record, record_files = make_record(job_id, track)
        records.append(record)
        files.update(record_files)
    detection.finish(job_id, records, files)


def count_cases(db):
    return db.scalar(select(func.count()).select_from(Case))


def test_a_finished_job_becomes_cases_with_their_files(worker, detection, db, storage, camera, clock):
    segment_id = received(db, storage)
    worker.run_once()
    finish(detection, "job1", 7, 9)
    worker.run_once()
    segment = reloaded(db, segment_id)
    assert (segment.state, segment.case_count, segment.finished_at) == ("done", 2, clock.now)
    cases = db.scalars(select(Case).order_by(Case.id)).all()
    assert [case.event_id for case in cases] == ["evt-job1-red_light-f00100-t7", "evt-job1-red_light-f00100-t9"]
    case = cases[0]
    assert (case.status, case.vehicle_class, case.ocr_status, case.ocr_text, case.segment_id) == ("pending", "car", "read", "TEST1234", segment_id)
    assert case.trigger_at == datetime(2026, 11, 19, 7, 0, 5, tzinfo=timezone.utc)
    assert case.record["event_id"] == case.event_id
    assert case.evidence == {
        "clip": "clip.mp4",
        "frames": [{"role": "before", "file": "before.jpg"}, {"role": "entry", "file": "entry.jpg"}, {"role": "after", "file": "after.jpg"}],
        "plate": "plate.png",
    }
    folder = storage.path(f"cases/{case.id}")
    assert sorted(path.name for path in folder.iterdir()) == ["after.jpg", "before.jpg", "clip.mp4", "entry.jpg", "plate.png"]
    assert (folder / "clip.mp4").read_bytes() == b"clip evt-job1-red_light-f00100-t7"


def test_an_import_stopped_halfway_goes_on_where_it_was(worker, detection, db, storage, camera):
    segment_id = received(db, storage)
    worker.run_once()
    finish(detection, "job1", 7, 9)
    worker.follow()
    first, _ = make_record("job1", 7)
    db.add(case_from_record(first, segment_id))  # imported before the worker stopped
    db.commit()
    worker.import_one()
    assert [case.event_id for case in db.scalars(select(Case).order_by(Case.id))] == [
        "evt-job1-red_light-f00100-t7", "evt-job1-red_light-f00100-t9",
    ]
    assert reloaded(db, segment_id).case_count == 2


def test_a_clip_sent_twice_gives_its_cases_twice(worker, detection, db, storage, camera):
    first, second = received(db, storage), received(db, storage)
    worker.run_once()
    finish(detection, "job1", 7)
    finish(detection, "job2", 7)
    worker.run_once()
    worker.run_once()  # one import per round
    assert (reloaded(db, first).case_count, reloaded(db, second).case_count) == (1, 1)
    assert count_cases(db) == 2


def test_results_the_service_deleted_fail_the_segment(worker, detection, db, storage, camera):
    segment_id = received(db, storage)
    worker.run_once()
    finish(detection, "job1", 7)
    detection.results["job1"][1].clear()  # the records are there, their files are not
    worker.run_once()
    segment = reloaded(db, segment_id)
    assert segment.state == "failed"
    assert "missing" in segment.failure
    assert count_cases(db) == 0
    assert not storage.path("cases/1").exists()


def test_an_import_waits_while_the_service_is_down(worker, detection, db, storage, camera):
    segment_id = received(db, storage)
    worker.run_once()
    finish(detection, "job1", 7)
    worker.follow()
    detection.down = True
    worker.import_one()
    assert (reloaded(db, segment_id).state, count_cases(db)) == ("importing", 0)
    detection.down = False
    worker.import_one()
    assert (reloaded(db, segment_id).state, count_cases(db)) == ("done", 1)


def test_a_failing_round_does_not_stop_the_worker(caplog):
    stop = threading.Event()

    class Flaky:
        rounds = 0

        def run_once(self):
            self.rounds += 1
            if self.rounds == 1:
                raise RuntimeError("the database is restarting")
            stop.set()

    flaky = Flaky()
    run(flaky, 0, stop)
    assert flaky.rounds == 2
    assert "worker round failed" in caplog.text

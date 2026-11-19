"""The worker (design, Section 6.2): a process of its own that moves segments through the detection service.
Each round it submits what was received, follows what the service is working on, and imports one finished job.
A step the service cannot answer now is left for the next round; a refusal, a failed job or a lost job ends the
segment as failed, with the reason."""

from __future__ import annotations

import logging
import signal
import threading
from collections.abc import Callable
from datetime import datetime
from typing import Any, Protocol

from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from tvd_review.accounts.sessions import utc_now
from tvd_review.cases.models import Case
from tvd_review.cases.records import case_from_record, evidence_files, stored_evidence
from tvd_review.db import make_engine, make_session_factory
from tvd_review.detection import build_detection
from tvd_review.detection.client import DetectionClient, DetectionError, JobGone, Refused
from tvd_review.segments.models import Segment
from tvd_review.settings import Settings
from tvd_review.storage import Storage

log = logging.getLogger("tvd_review.worker")


class Worker:
    def __init__(
        self, sessions: sessionmaker[Session], detection: DetectionClient, storage: Storage,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self.sessions = sessions
        self.detection = detection
        self.storage = storage
        self.clock = clock

    def run_once(self) -> None:
        self.submit()
        self.follow()
        self.import_one()

    def submit(self) -> None:
        """Sends each received segment, oldest first. If the service does not answer, the rest wait for the next round."""
        with self.sessions() as db:
            for segment in db.scalars(select(Segment).where(Segment.state == "received").order_by(Segment.id)).all():
                try:
                    job_id = self.detection.submit(self.storage.path(segment.video_path), segment.camera_id, segment.recorded_at)
                except DetectionError as error:
                    log.warning("detection service unavailable, segment %s waits: %s", segment.id, error)
                    return
                except Refused as refusal:
                    self._fail(segment, refusal.reason)
                else:
                    segment.state, segment.service_job_id = "queued", job_id
                    log.info("segment %s sent as job %s", segment.id, job_id)
                db.commit()

    def follow(self) -> None:
        """Asks the service about each segment it has: running becomes processing with its progress, done becomes importing."""
        with self.sessions() as db:
            in_service = select(Segment).where(Segment.state.in_(("queued", "processing"))).order_by(Segment.id)
            for segment in db.scalars(in_service).all():
                try:
                    job = self.detection.job(segment.service_job_id)
                except DetectionError as error:
                    log.warning("detection service unavailable: %s", error)
                    return
                except JobGone:
                    self._fail(segment, f"The detection service no longer has job {segment.service_job_id}")
                else:
                    if job.state == "running":
                        segment.state, segment.stage = "processing", job.stage
                        segment.frames_done, segment.frames_total = job.frames_done, job.frames_total
                    elif job.state == "done":
                        segment.state, segment.stage = "importing", None
                    elif job.state == "failed":
                        self._fail(segment, job.failure or "The detection service failed on this video")
                db.commit()

    def import_one(self) -> None:
        """Imports the oldest finished job: one case per record, its files copied, each case committed on its own.
        An event already imported is skipped, so a worker stopped halfway goes on where it was."""
        with self.sessions() as db:
            segment = db.scalars(select(Segment).where(Segment.state == "importing").order_by(Segment.id).limit(1)).first()
            if segment is None:
                return
            job_id = segment.service_job_id
            try:
                records = self.detection.records(job_id)
            except DetectionError as error:
                log.warning("detection service unavailable, the import of segment %s waits: %s", segment.id, error)
                return
            except (JobGone, Refused) as error:
                self._fail(segment, f"The results of job {job_id} could not be read: {error}")
                db.commit()
                return
            for record in records:
                if db.scalar(select(Case.id).where(Case.event_id == record["event_id"])) is not None:
                    continue
                case = case_from_record(record, segment.id)
                db.add(case)
                db.flush()  # gives the case its id, which names its folder
                folder = f"cases/{case.id}"
                try:
                    self._copy_files(job_id, record["evidence"], case.id)
                except DetectionError as error:
                    db.rollback()
                    self.storage.delete_folder(folder)
                    log.warning("detection service unavailable, the import of segment %s waits: %s", segment.id, error)
                    return
                except JobGone as error:
                    db.rollback()
                    self.storage.delete_folder(folder)
                    self._fail(segment, f"The files of job {job_id} are missing: {error}")
                    db.commit()
                    return
                case.evidence = stored_evidence(record["evidence"])
                db.commit()
            segment.state = "done"
            segment.case_count = db.scalar(select(func.count()).select_from(Case).where(Case.segment_id == segment.id))
            segment.finished_at = self.clock()
            db.commit()
            log.info("segment %s done: %s cases", segment.id, segment.case_count)

    def _copy_files(self, job_id: str, evidence: dict[str, Any], case_id: int) -> None:
        for source, name in evidence_files(evidence).items():
            self.detection.download(job_id, source, self.storage.path(self.storage.case_file(case_id, name)))

    def _fail(self, segment: Segment, reason: str) -> None:
        segment.state, segment.failure, segment.finished_at = "failed", reason, self.clock()
        log.info("segment %s failed: %s", segment.id, reason)


class Round(Protocol):
    def run_once(self) -> None: ...


def run(worker: Round, interval: float, stop: threading.Event) -> None:
    """Rounds until ``stop`` is set. A round that fails is logged, and the next one tries again."""
    while not stop.is_set():
        try:
            worker.run_once()
        except Exception:
            log.exception("worker round failed")
        stop.wait(interval)


def main() -> None:
    """python -m tvd_review.worker: the settings are the API's (REVIEW_* variables). SIGTERM ends it after its round."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    settings = Settings()
    engine = make_engine(settings.database_url)
    worker = Worker(make_session_factory(engine), build_detection(settings), Storage(settings.storage_dir))
    stop = threading.Event()
    for signal_number in (signal.SIGTERM, signal.SIGINT):
        signal.signal(signal_number, lambda *_: stop.set())
    log.info("worker started: detection %s, a round every %s s", settings.detection_mode, settings.worker_interval_seconds)
    try:
        run(worker, settings.worker_interval_seconds, stop)
    finally:
        engine.dispose()
        log.info("worker stopped")


if __name__ == "__main__":
    main()

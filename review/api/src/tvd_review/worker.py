"""The worker (design, Section 6.2): a process of its own that moves segments through the detection service.
Each round it submits what was received and follows what the service is working on (and, from Task 9, imports one
finished job). A step the service cannot answer now is left for the next round; a refusal, a failed job or a lost
job ends the segment as failed, with the reason."""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from tvd_review.accounts.sessions import utc_now
from tvd_review.detection.client import DetectionClient, DetectionError, JobGone, Refused
from tvd_review.segments.models import Segment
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

    def _fail(self, segment: Segment, reason: str) -> None:
        segment.state, segment.failure, segment.finished_at = "failed", reason, self.clock()
        log.info("segment %s failed: %s", segment.id, reason)

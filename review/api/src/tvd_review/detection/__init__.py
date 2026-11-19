"""How the app reaches the detection service: one interface, an HTTP and a recorded implementation (design, Section 5)."""

from tvd_review.detection.client import DetectionClient
from tvd_review.settings import Settings


def build_detection(settings: Settings) -> DetectionClient:
    """The client the settings name: the service over HTTP, or the recordings for the offline demo."""
    if settings.detection_mode == "recorded":
        from tvd_review.detection.recorded import RecordedDetectionClient

        return RecordedDetectionClient(settings.recordings_dir)
    from tvd_review.detection.http import HttpDetectionClient

    return HttpDetectionClient(settings.detection_url)

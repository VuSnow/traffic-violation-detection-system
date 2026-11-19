"""How the app reaches the detection service: one interface, an HTTP and a recorded implementation (design, Section 5)."""

from tvd_review.detection.client import DetectionClient
from tvd_review.settings import Settings


def build_detection(settings: Settings) -> DetectionClient:
    """The client the settings name."""
    from tvd_review.detection.http import HttpDetectionClient

    return HttpDetectionClient(settings.detection_url)

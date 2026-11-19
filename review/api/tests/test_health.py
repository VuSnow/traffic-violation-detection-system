from fastapi.testclient import TestClient

from tvd_review.app import create_app
from tvd_review.health import HealthCheck, overall
from fakes import FakeDetectionClient


class Fixed(HealthCheck):
    def __init__(self, name: str, critical: bool, result: str) -> None:
        self.name, self.critical, self.result = name, critical, result

    def run(self) -> str:
        return self.result


def test_health_is_ok_when_the_database_and_the_detection_service_answer(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "checks": {"database": "ok", "detection": "ok"}}


def test_health_fails_when_the_database_does_not_answer(settings, hasher, clock):
    broken = settings.model_copy(update={"database_url": "postgresql+psycopg://nobody:none@127.0.0.1:1/none"})
    with TestClient(create_app(broken, hasher=hasher, clock=clock, detection=FakeDetectionClient())) as client:
        response = client.get("/api/health")
    assert response.status_code == 503
    assert response.json()["status"] == "failing"
    assert response.json()["checks"]["database"].startswith("unreachable: ")


def test_a_broken_optional_check_only_degrades():
    report = overall([Fixed("database", True, "ok"), Fixed("detection", False, "unreachable: ConnectError")])
    assert report.status == "degraded"
    assert report.checks == {"database": "ok", "detection": "unreachable: ConnectError"}


def test_a_broken_critical_check_fails():
    report = overall([Fixed("database", True, "unreachable: OperationalError"), Fixed("detection", False, "ok")])
    assert report.status == "failing"


def test_health_is_degraded_while_the_detection_service_does_not_answer(client, detection):
    detection.down = True
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "degraded", "checks": {"database": "ok", "detection": "unreachable: ConnectError"}}

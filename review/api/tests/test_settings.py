import pytest
from pydantic import ValidationError

from tvd_review.settings import Settings

URL = "postgresql+psycopg://review:secret@127.0.0.1:55432/review"


def test_settings_come_from_review_variables(monkeypatch):
    monkeypatch.setenv("REVIEW_DATABASE_URL", URL)
    monkeypatch.setenv("REVIEW_SESSION_HOURS", "2")
    settings = Settings(_env_file=None)
    assert settings.database_url == URL
    assert settings.session_hours == 2


def test_defaults_follow_the_design():
    settings = Settings(database_url=URL, _env_file=None)
    assert settings.session_hours == 8
    assert settings.cookie_name == "tvd_session"
    assert settings.cookie_secure is False


def test_a_missing_database_url_is_refused(monkeypatch):
    monkeypatch.delenv("REVIEW_DATABASE_URL", raising=False)
    with pytest.raises(ValidationError, match="database_url"):
        Settings(_env_file=None)


def test_a_session_must_last_some_time():
    with pytest.raises(ValidationError, match="session_hours"):
        Settings(database_url=URL, session_hours=0, _env_file=None)


def test_part_7_defaults_follow_the_design():
    settings = Settings(database_url=URL, _env_file=None)
    assert settings.detection_mode == "http"
    assert settings.detection_url == "http://127.0.0.1:8040"
    assert settings.max_upload_mb == 4096
    assert settings.worker_interval_seconds == 5
    assert settings.camera_key is None


def test_a_short_camera_key_is_refused():
    with pytest.raises(ValidationError, match="camera_key"):
        Settings(database_url=URL, camera_key="ngan-qua", _env_file=None)


def test_only_the_two_detection_modes_are_known():
    with pytest.raises(ValidationError, match="detection_mode"):
        Settings(database_url=URL, detection_mode="magic", _env_file=None)

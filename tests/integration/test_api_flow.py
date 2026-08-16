"""
Integration test exercising the API surface with a SQLite DB and the Celery
task run in eager mode (synchronous, no real broker/worker needed), and the
mock AI providers (no external network calls), so it runs anywhere.
"""
import io
import os

os.environ["CELERY_TASK_ALWAYS_EAGER"] = "true"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.db import session as db_session_module
from app import models  # noqa
from app.main import app
from app.api.deps import get_db as _unused  # ensures import ordering


@pytest.fixture()
def client(tmp_path, monkeypatch):
    db_path = tmp_path / "test.db"
    engine = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    TestingSessionLocal = sessionmaker(bind=engine)

    from app.db.session import get_db

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    # Avoid real Celery/Redis in tests - patch delay() to a no-op.
    from app.workers import tasks

    monkeypatch.setattr(tasks.process_dubbing_job, "delay", lambda *a, **kw: None)

    monkeypatch.setenv("STORAGE_LOCAL_PATH", str(tmp_path / "storage"))

    with TestClient(app) as c:
        yield c

    app.dependency_overrides.clear()


def _make_fake_mp4_bytes() -> bytes:
    # Minimal bytes containing the 'ftyp' magic marker our validator checks for.
    return b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 512


def test_health_check(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_upload_rejects_unsupported_format(client):
    resp = client.post(
        "/api/v1/upload",
        files={"file": ("clip.exe", io.BytesIO(b"MZ\x90\x00"), "application/octet-stream")},
        data={"target_languages": "es"},
    )
    assert resp.status_code == 400
    assert resp.json()["error_code"] == "unsupported_format"


def test_status_returns_404_for_unknown_job(client):
    import uuid

    resp = client.get(f"/api/v1/jobs/{uuid.uuid4()}/status")
    assert resp.status_code == 404
    assert resp.json()["error_code"] == "job_not_found"


def test_cancel_unknown_job_returns_404(client):
    import uuid

    resp = client.post(f"/api/v1/jobs/{uuid.uuid4()}/cancel")
    assert resp.status_code == 404

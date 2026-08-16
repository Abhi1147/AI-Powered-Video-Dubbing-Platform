from app.config import Settings


def test_default_processing_limits_load():
    s = Settings()
    assert s.MAX_UPLOAD_SIZE_MB > 0
    assert "mp4" in [f.lower() for f in s.ALLOWED_VIDEO_FORMATS]


def test_env_var_overrides_yaml(monkeypatch):
    monkeypatch.setenv("MAX_UPLOAD_SIZE_MB", "999")
    s = Settings()
    assert s.MAX_UPLOAD_SIZE_MB == 999

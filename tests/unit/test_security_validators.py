import pytest

from app.core.exceptions import FileTooLargeError, UnsupportedFormatError
from app.core.security import validate_extension, validate_magic_bytes, validate_size


def test_validate_extension_accepts_supported_formats():
    assert validate_extension("clip.mp4") == "mp4"
    assert validate_extension("clip.MOV") == "mov"


def test_validate_extension_rejects_unsupported_format():
    with pytest.raises(UnsupportedFormatError):
        validate_extension("clip.exe")


def test_validate_magic_bytes_rejects_mismatched_content():
    fake_mp4_header = b"NOT_A_REAL_MP4_HEADER_AT_ALL_000000"
    with pytest.raises(UnsupportedFormatError):
        validate_magic_bytes(fake_mp4_header, "mp4")


def test_validate_magic_bytes_accepts_real_mp4_signature():
    real_header = b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 40
    validate_magic_bytes(real_header, "mp4")  # should not raise


def test_validate_size_rejects_oversized_file(monkeypatch):
    from app import config as config_module

    monkeypatch.setattr(config_module.settings, "MAX_UPLOAD_SIZE_MB", 1)
    with pytest.raises(FileTooLargeError):
        validate_size(5 * 1024 * 1024)

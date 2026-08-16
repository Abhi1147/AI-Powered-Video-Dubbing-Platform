"""
Security utilities (Requirement #17).

- File validation: extension AND magic-byte (content-type sniffing) checks,
  so a renamed .exe can't sneak through as "video.mp4".
- Size validation.
- Simple sliding-window rate limiter (in-memory here; swap for a Redis-backed
  limiter such as slowapi's RedisStorage in production - see comment below).
"""
from __future__ import annotations

import time
from collections import defaultdict, deque
from pathlib import Path

from app.config import settings
from app.core.exceptions import FileTooLargeError, RateLimitExceededError, UnsupportedFormatError

# Magic byte signatures for the formats we accept. Cheap, dependency-light
# alternative to `python-magic` (which we also list in requirements.txt for
# a more thorough check if libmagic is available on the host).
_MAGIC_SIGNATURES = {
    "mp4": [b"ftyp"],
    "mov": [b"ftyp", b"moov"],
    "mkv": [b"\x1a\x45\xdf\xa3"],
    "avi": [b"RIFF"],
}


def validate_extension(filename: str) -> str:
    ext = Path(filename).suffix.lower().lstrip(".")
    if ext not in [f.lower() for f in settings.ALLOWED_VIDEO_FORMATS]:
        raise UnsupportedFormatError(
            f"Format '.{ext}' is not supported. Allowed: {settings.ALLOWED_VIDEO_FORMATS}"
        )
    return ext


def validate_magic_bytes(header: bytes, ext: str) -> None:
    signatures = _MAGIC_SIGNATURES.get(ext, [])
    if not signatures:
        return
    if not any(sig in header[:64] for sig in signatures):
        raise UnsupportedFormatError(
            f"File content does not match its extension ('.{ext}'). Possible corrupt or "
            "disguised upload."
        )


def validate_size(size_bytes: int) -> None:
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if size_bytes > max_bytes:
        raise FileTooLargeError(
            f"File is {size_bytes / (1024*1024):.1f}MB, exceeds limit of "
            f"{settings.MAX_UPLOAD_SIZE_MB}MB"
        )


class SlidingWindowRateLimiter:
    """
    Simple per-key sliding window limiter.

    In a multi-process/multi-node deployment this should be backed by Redis
    (INCR + EXPIRE, or a Lua sliding-window script) instead of an in-memory
    dict, since each API pod would otherwise track its own independent
    counters. The interface below is intentionally storage-agnostic so
    swapping the backend doesn't touch call sites.
    """

    def __init__(self, limit_per_minute: int):
        self.limit = limit_per_minute
        self._hits: dict[str, deque] = defaultdict(deque)

    def check(self, key: str) -> None:
        now = time.time()
        window_start = now - 60
        q = self._hits[key]
        while q and q[0] < window_start:
            q.popleft()
        if len(q) >= self.limit:
            raise RateLimitExceededError(f"Rate limit of {self.limit}/min exceeded for {key}")
        q.append(now)


rate_limiter = SlidingWindowRateLimiter(settings.RATE_LIMIT_PER_MINUTE)

"""Reusable request/file validation helpers (Requirement #1 + #17)."""
from app.config import settings
from app.core.exceptions import VideoTooLongError
from app.utils.ffmpeg_utils import get_video_duration


def validate_video_duration(video_path: str) -> float:
    duration = get_video_duration(video_path)
    if duration > settings.MAX_VIDEO_DURATION_SECONDS:
        raise VideoTooLongError(
            f"Video duration {duration:.0f}s exceeds max of {settings.MAX_VIDEO_DURATION_SECONDS}s"
        )
    return duration

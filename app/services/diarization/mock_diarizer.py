"""Mock diarizer - splits audio into fixed-length alternating-speaker chunks.
Used when pyannote / HF credentials are unavailable, so the pipeline still
runs end-to-end in dev/CI without gated-model access."""
from app.services.diarization.base import BaseDiarizer, DiarizedSegment
from app.utils.ffmpeg_utils import get_audio_duration


class MockDiarizer(BaseDiarizer):
    name = "mock"

    def __init__(self, chunk_seconds: float = 8.0, num_speakers: int = 2):
        self.chunk_seconds = chunk_seconds
        self.num_speakers = num_speakers

    def diarize(self, audio_path: str) -> list[DiarizedSegment]:
        duration = get_audio_duration(audio_path)
        segments = []
        t = 0.0
        i = 0
        while t < duration:
            end = min(t + self.chunk_seconds, duration)
            speaker = f"SPEAKER_{i % self.num_speakers:02d}"
            segments.append(DiarizedSegment(speaker_label=speaker, start=t, end=end))
            t = end
            i += 1
        return segments

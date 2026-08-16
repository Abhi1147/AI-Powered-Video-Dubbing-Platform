"""
pyannote.audio-based speaker diarization (Requirement #2).

Requires a HuggingFace token with access to pyannote/speaker-diarization
gated models, set via HUGGINGFACE_TOKEN. Falls back to raising ProviderError
if unavailable - the pipeline orchestrator catches this and uses the mock
diarizer so local/dev/CI runs still work end-to-end.
"""
import os

from app.core.exceptions import ProviderError
from app.services.diarization.base import BaseDiarizer, DiarizedSegment


class PyannoteDiarizer(BaseDiarizer):
    name = "pyannote"

    def __init__(self):
        self._pipeline = None

    def _load(self):
        if self._pipeline is None:
            token = os.getenv("HUGGINGFACE_TOKEN")
            if not token:
                raise ProviderError("HUGGINGFACE_TOKEN not configured for pyannote diarization")
            try:
                from pyannote.audio import Pipeline

                self._pipeline = Pipeline.from_pretrained(
                    "pyannote/speaker-diarization-3.1", use_auth_token=token
                )
            except Exception as e:
                raise ProviderError(f"Failed to load pyannote pipeline: {e}")
        return self._pipeline

    def diarize(self, audio_path: str) -> list[DiarizedSegment]:
        pipeline = self._load()
        diarization = pipeline(audio_path)
        segments = []
        for turn, _, speaker in diarization.itertracks(yield_label=True):
            segments.append(DiarizedSegment(speaker_label=speaker, start=turn.start, end=turn.end))
        return segments

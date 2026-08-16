"""Speech-to-Text provider abstraction (Requirement #10)."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class TranscriptSegment:
    speaker_label: str
    start: float
    end: float
    text: str
    language: str | None = None


@dataclass
class STTResult:
    detected_language: str
    segments: list[TranscriptSegment]


class BaseSTTProvider(ABC):
    """All STT providers (Whisper, Deepgram, AssemblyAI, Google) implement this."""

    name: str = "base"

    @abstractmethod
    def transcribe(self, audio_path: str, diarized_segments: list[dict]) -> STTResult:
        """
        Transcribe audio, mapping text onto the already-diarized speaker
        segments (start/end/speaker_label) so speaker mapping is preserved
        end-to-end through translation and TTS.
        """
        raise NotImplementedError

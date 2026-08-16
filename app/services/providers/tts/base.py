"""Text-to-Speech / voice cloning provider abstraction (Requirement #10)."""
from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class SynthesisResult:
    audio_path: str  # local path to synthesized wav/mp3 for this segment
    duration_seconds: float


class BaseTTSProvider(ABC):
    name: str = "base"

    @abstractmethod
    def get_or_create_voice(self, speaker_label: str, reference_audio_path: str | None) -> str:
        """
        Return a provider-specific voice_id for this speaker, cloning from
        the reference sample if the provider supports voice cloning and one
        is given (preserves speaker identity / voice characteristics).
        """
        raise NotImplementedError

    @abstractmethod
    def synthesize(
        self, text: str, voice_id: str, target_duration_seconds: float, output_path: str
    ) -> SynthesisResult:
        """
        Synthesize speech for `text` using `voice_id`, targeting
        `target_duration_seconds` where the provider supports pacing control
        (helps keep A/V sync - Requirement #6).
        """
        raise NotImplementedError

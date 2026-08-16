"""Coqui TTS - open-source, self-hostable voice cloning (XTTS). Good for on-prem/no-vendor-lockin."""
from app.core.exceptions import ProviderError
from app.services.providers.tts.base import BaseTTSProvider, SynthesisResult


class CoquiTTSProvider(BaseTTSProvider):
    name = "coqui"

    def __init__(self):
        self._tts = None

    def _load(self):
        if self._tts is None:
            try:
                from TTS.api import TTS

                self._tts = TTS("tts_models/multilingual/multi-dataset/xtts_v2")
            except Exception as e:
                raise ProviderError(f"Failed to load local Coqui XTTS model: {e}")
        return self._tts

    def get_or_create_voice(self, speaker_label: str, reference_audio_path: str | None) -> str:
        # Coqui XTTS clones directly from a reference wav at synthesis time -
        # no separate "voice id" registration step needed.
        return reference_audio_path or "default"

    def synthesize(
        self, text: str, voice_id: str, target_duration_seconds: float, output_path: str
    ) -> SynthesisResult:
        tts = self._load()
        tts.tts_to_file(
            text=text,
            speaker_wav=voice_id if voice_id != "default" else None,
            language="en",
            file_path=output_path,
        )
        from app.utils.ffmpeg_utils import get_audio_duration

        return SynthesisResult(audio_path=output_path, duration_seconds=get_audio_duration(output_path))

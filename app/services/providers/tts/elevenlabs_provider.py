"""ElevenLabs TTS/voice-cloning provider - best-in-class voice cloning + emotional tone."""
from app.config import settings
from app.core.exceptions import ProviderError
from app.services.providers.tts.base import BaseTTSProvider, SynthesisResult


class ElevenLabsTTSProvider(BaseTTSProvider):
    name = "elevenlabs"

    def __init__(self):
        self._voice_cache: dict[str, str] = {}

    def get_or_create_voice(self, speaker_label: str, reference_audio_path: str | None) -> str:
        if not settings.ELEVENLABS_API_KEY:
            raise ProviderError("ELEVENLABS_API_KEY not configured")
        if speaker_label in self._voice_cache:
            return self._voice_cache[speaker_label]

        from elevenlabs.client import ElevenLabs

        client = ElevenLabs(api_key=settings.ELEVENLABS_API_KEY)
        if reference_audio_path:
            voice = client.voices.ivc.create(
                name=f"dub-{speaker_label}", files=[open(reference_audio_path, "rb")]
            )
            voice_id = voice.voice_id
        else:
            voice_id = "21m00Tcm4TlvDq8ikWAM"  # default pre-made voice as fallback
        self._voice_cache[speaker_label] = voice_id
        return voice_id

    def synthesize(
        self, text: str, voice_id: str, target_duration_seconds: float, output_path: str
    ) -> SynthesisResult:
        from elevenlabs.client import ElevenLabs

        client = ElevenLabs(api_key=settings.ELEVENLABS_API_KEY)
        audio = client.text_to_speech.convert(
            voice_id=voice_id,
            text=text,
            model_id="eleven_multilingual_v2",
        )
        with open(output_path, "wb") as f:
            for chunk in audio:
                f.write(chunk)

        from app.utils.ffmpeg_utils import get_audio_duration

        duration = get_audio_duration(output_path)
        return SynthesisResult(audio_path=output_path, duration_seconds=duration)

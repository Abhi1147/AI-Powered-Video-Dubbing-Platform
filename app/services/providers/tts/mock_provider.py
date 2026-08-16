"""Mock TTS provider - generates silent placeholder audio of the target duration
so the pipeline (and A/V mux stage) can run end-to-end without any external
TTS credentials or heavy local models installed."""
from app.services.providers.tts.base import BaseTTSProvider, SynthesisResult
from app.utils.ffmpeg_utils import generate_silence


class MockTTSProvider(BaseTTSProvider):
    name = "mock"

    def get_or_create_voice(self, speaker_label: str, reference_audio_path: str | None) -> str:
        return f"mock-voice-{speaker_label}"

    def synthesize(
        self, text: str, voice_id: str, target_duration_seconds: float, output_path: str
    ) -> SynthesisResult:
        duration = max(target_duration_seconds, 0.5)
        generate_silence(output_path, duration)
        return SynthesisResult(audio_path=output_path, duration_seconds=duration)

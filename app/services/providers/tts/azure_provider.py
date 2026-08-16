"""Azure Cognitive Services Speech - TTS with SSML pacing control for sync."""
import requests

from app.config import settings
from app.core.exceptions import ProviderError
from app.services.providers.tts.base import BaseTTSProvider, SynthesisResult


class AzureTTSProvider(BaseTTSProvider):
    name = "azure"

    def get_or_create_voice(self, speaker_label: str, reference_audio_path: str | None) -> str:
        # Azure's custom neural voice cloning requires an async training pipeline
        # (Custom Neural Voice) outside the scope of a synchronous call; in
        # production this would kick off a training job and poll for readiness.
        # For now, deterministically map speakers to a rotating set of stock voices.
        stock_voices = ["en-US-JennyNeural", "en-US-GuyNeural", "en-US-AriaNeural", "en-US-DavisNeural"]
        idx = abs(hash(speaker_label)) % len(stock_voices)
        return stock_voices[idx]

    def synthesize(
        self, text: str, voice_id: str, target_duration_seconds: float, output_path: str
    ) -> SynthesisResult:
        if not settings.AZURE_SPEECH_KEY:
            raise ProviderError("AZURE_SPEECH_KEY not configured")
        ssml = (
            f'<speak version="1.0" xml:lang="en-US">'
            f'<voice name="{voice_id}"><prosody rate="0%">{text}</prosody></voice></speak>'
        )
        resp = requests.post(
            f"https://{settings.AZURE_SPEECH_REGION}.tts.speech.microsoft.com/cognitiveservices/v1",
            headers={
                "Ocp-Apim-Subscription-Key": settings.AZURE_SPEECH_KEY,
                "Content-Type": "application/ssml+xml",
                "X-Microsoft-OutputFormat": "audio-16khz-128kbitrate-mono-mp3",
            },
            data=ssml.encode("utf-8"),
            timeout=60,
        )
        if resp.status_code != 200:
            raise ProviderError(f"Azure TTS request failed: {resp.status_code}")
        with open(output_path, "wb") as f:
            f.write(resp.content)

        from app.utils.ffmpeg_utils import get_audio_duration

        return SynthesisResult(audio_path=output_path, duration_seconds=get_audio_duration(output_path))

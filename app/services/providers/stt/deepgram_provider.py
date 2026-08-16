"""Deepgram STT provider - cloud, low-latency, good for real-time-ish pipelines."""
import requests

from app.config import settings
from app.core.exceptions import ProviderError
from app.services.providers.stt.base import BaseSTTProvider, STTResult, TranscriptSegment
from app.services.providers.stt.whisper_provider import _align_to_speakers


class DeepgramSTTProvider(BaseSTTProvider):
    name = "deepgram"

    def transcribe(self, audio_path: str, diarized_segments: list[dict]) -> STTResult:
        if not settings.DEEPGRAM_API_KEY:
            raise ProviderError("DEEPGRAM_API_KEY not configured")
        with open(audio_path, "rb") as f:
            resp = requests.post(
                "https://api.deepgram.com/v1/listen",
                params={"punctuate": "true", "detect_language": "true", "utterances": "true"},
                headers={
                    "Authorization": f"Token {settings.DEEPGRAM_API_KEY}",
                    "Content-Type": "audio/*",
                },
                data=f.read(),
                timeout=120,
            )
        if resp.status_code != 200:
            raise ProviderError(f"Deepgram request failed: {resp.status_code} {resp.text[:200]}")
        data = resp.json()
        utterances = data.get("results", {}).get("utterances", [])
        raw_segments = [{"start": u["start"], "end": u["end"], "text": u["transcript"]} for u in utterances]
        language = data.get("results", {}).get("channels", [{}])[0].get("detected_language", "en")
        aligned = _align_to_speakers(raw_segments, diarized_segments)
        return STTResult(detected_language=language, segments=aligned)

"""AssemblyAI STT provider - offers built-in diarization + high accuracy on English."""
import time

import requests

from app.config import settings
from app.core.exceptions import ProviderError
from app.services.providers.stt.base import BaseSTTProvider, STTResult, TranscriptSegment
from app.services.providers.stt.whisper_provider import _align_to_speakers

_BASE = "https://api.assemblyai.com/v2"


class AssemblyAISTTProvider(BaseSTTProvider):
    name = "assemblyai"

    def transcribe(self, audio_path: str, diarized_segments: list[dict]) -> STTResult:
        if not settings.ASSEMBLYAI_API_KEY:
            raise ProviderError("ASSEMBLYAI_API_KEY not configured")
        headers = {"authorization": settings.ASSEMBLYAI_API_KEY}

        with open(audio_path, "rb") as f:
            upload = requests.post(f"{_BASE}/upload", headers=headers, data=f, timeout=120)
        upload.raise_for_status()
        audio_url = upload.json()["upload_url"]

        job = requests.post(
            f"{_BASE}/transcript",
            headers=headers,
            json={"audio_url": audio_url, "language_detection": True},
            timeout=30,
        ).json()
        transcript_id = job["id"]

        for _ in range(120):  # poll up to ~10 min
            status = requests.get(f"{_BASE}/transcript/{transcript_id}", headers=headers, timeout=30).json()
            if status["status"] == "completed":
                words = status.get("words", [])
                raw_segments = [
                    {"start": w["start"] / 1000, "end": w["end"] / 1000, "text": w["text"]} for w in words
                ]
                aligned = _align_to_speakers(raw_segments, diarized_segments)
                return STTResult(detected_language=status.get("language_code", "en"), segments=aligned)
            if status["status"] == "error":
                raise ProviderError(f"AssemblyAI transcription failed: {status.get('error')}")
            time.sleep(5)
        raise ProviderError("AssemblyAI transcription timed out")

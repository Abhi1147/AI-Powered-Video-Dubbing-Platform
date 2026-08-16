"""
Mock STT provider used automatically when no provider API key is configured
and no local Whisper model is desired (e.g. fast CI runs, local dev without
GPU/network). Produces deterministic placeholder transcripts so the full
pipeline (diarization -> STT -> translation -> TTS -> mux) can be exercised
end-to-end without any external dependency.
"""
from app.services.providers.stt.base import BaseSTTProvider, STTResult, TranscriptSegment


class MockSTTProvider(BaseSTTProvider):
    name = "mock"

    def transcribe(self, audio_path: str, diarized_segments: list[dict]) -> STTResult:
        segments = [
            TranscriptSegment(
                speaker_label=d["speaker_label"],
                start=d["start"],
                end=d["end"],
                text=f"[mock transcript for {d['speaker_label']} {d['start']:.1f}-{d['end']:.1f}s]",
            )
            for d in diarized_segments
        ]
        return STTResult(detected_language="en", segments=segments)

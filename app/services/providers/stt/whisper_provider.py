"""
Local Whisper (faster-whisper) provider.

Runs fully offline/on-prem - good default because it needs no external API
key and works in air-gapped or cost-sensitive deployments. Swap to Deepgram/
AssemblyAI/Google for lower latency or higher accuracy on noisy audio.
"""
from app.core.logging_config import get_logger
from app.services.providers.stt.base import BaseSTTProvider, STTResult, TranscriptSegment

logger = get_logger(__name__)


class WhisperSTTProvider(BaseSTTProvider):
    name = "whisper"

    def __init__(self, model_size: str = "base"):
        self.model_size = model_size
        self._model = None

    def _load_model(self):
        if self._model is None:
            from faster_whisper import WhisperModel

            self._model = WhisperModel(self.model_size, device="auto", compute_type="int8")
        return self._model

    def transcribe(self, audio_path: str, diarized_segments: list[dict]) -> STTResult:
        model = self._load_model()
        segments, info = model.transcribe(audio_path, vad_filter=True)

        raw_segments = [{"start": s.start, "end": s.end, "text": s.text.strip()} for s in segments]
        aligned = _align_to_speakers(raw_segments, diarized_segments)
        return STTResult(detected_language=info.language, segments=aligned)


def _align_to_speakers(raw_segments: list[dict], diarized_segments: list[dict]) -> list[TranscriptSegment]:
    """Assign each ASR segment to the diarized speaker with maximal time overlap."""
    aligned = []
    for seg in raw_segments:
        best_label, best_overlap = "SPEAKER_00", 0.0
        for d in diarized_segments:
            overlap = max(0.0, min(seg["end"], d["end"]) - max(seg["start"], d["start"]))
            if overlap > best_overlap:
                best_overlap, best_label = overlap, d["speaker_label"]
        aligned.append(
            TranscriptSegment(
                speaker_label=best_label, start=seg["start"], end=seg["end"], text=seg["text"]
            )
        )
    return aligned

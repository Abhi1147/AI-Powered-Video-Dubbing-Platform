"""Mock translation provider - used when no provider credentials are configured."""
from app.services.providers.translation.base import BaseTranslationProvider, TranslationSegment


class MockTranslationProvider(BaseTranslationProvider):
    name = "mock"

    def translate_segments(
        self, segments: list[dict], source_language: str, target_language: str
    ) -> list[TranslationSegment]:
        return [
            TranslationSegment(
                speaker_label=s["speaker_label"],
                start=s["start"],
                end=s["end"],
                source_text=s["text"],
                translated_text=f"[{target_language}] {s['text']}",
            )
            for s in segments
        ]

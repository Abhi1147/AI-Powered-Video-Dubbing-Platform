"""DeepL translation provider - strong for European language pairs, no LLM context window needed."""
import requests

from app.config import settings
from app.core.exceptions import ProviderError
from app.services.providers.translation.base import BaseTranslationProvider, TranslationSegment


class DeepLTranslationProvider(BaseTranslationProvider):
    name = "deepl"

    def translate_segments(
        self, segments: list[dict], source_language: str, target_language: str
    ) -> list[TranslationSegment]:
        if not settings.DEEPL_API_KEY:
            raise ProviderError("DEEPL_API_KEY not configured")
        resp = requests.post(
            "https://api-free.deepl.com/v2/translate",
            headers={"Authorization": f"DeepL-Auth-Key {settings.DEEPL_API_KEY}"},
            data={
                "text": [s["text"] for s in segments],
                "target_lang": target_language.upper(),
                "source_lang": source_language.upper() if source_language else None,
            },
            timeout=60,
        )
        if resp.status_code != 200:
            raise ProviderError(f"DeepL request failed: {resp.status_code} {resp.text[:200]}")
        translations = resp.json()["translations"]
        return [
            TranslationSegment(
                speaker_label=s["speaker_label"],
                start=s["start"],
                end=s["end"],
                source_text=s["text"],
                translated_text=t["text"],
            )
            for s, t in zip(segments, translations)
        ]

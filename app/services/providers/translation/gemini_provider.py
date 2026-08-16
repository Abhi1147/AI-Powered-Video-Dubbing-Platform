"""Google Gemini translation provider."""
import json

import requests

from app.config import settings
from app.core.exceptions import ProviderError
from app.services.providers.translation.base import BaseTranslationProvider, TranslationSegment

_PROMPT = (
    "Translate the text field of every segment into {target_language}, preserving tone and "
    "conversational flow. Respond with ONLY a JSON array, same order, each item as "
    '{{"translated_text": "..."}}. Segments: {segments}'
)


class GeminiTranslationProvider(BaseTranslationProvider):
    name = "gemini"

    def translate_segments(
        self, segments: list[dict], source_language: str, target_language: str
    ) -> list[TranslationSegment]:
        if not settings.GEMINI_API_KEY:
            raise ProviderError("GEMINI_API_KEY not configured")
        payload = [{"speaker": s["speaker_label"], "text": s["text"]} for s in segments]
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"gemini-1.5-flash:generateContent?key={settings.GEMINI_API_KEY}"
        )
        body = {
            "contents": [
                {
                    "parts": [
                        {
                            "text": _PROMPT.format(
                                target_language=target_language,
                                segments=json.dumps(payload, ensure_ascii=False),
                            )
                        }
                    ]
                }
            ]
        }
        resp = requests.post(url, json=body, timeout=60)
        if resp.status_code != 200:
            raise ProviderError(f"Gemini request failed: {resp.status_code} {resp.text[:200]}")
        text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
        translations = json.loads(text)
        return [
            TranslationSegment(
                speaker_label=s["speaker_label"],
                start=s["start"],
                end=s["end"],
                source_text=s["text"],
                translated_text=t.get("translated_text", ""),
            )
            for s, t in zip(segments, translations)
        ]

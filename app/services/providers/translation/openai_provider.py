"""OpenAI GPT translation provider - full-transcript-context translation."""
import json

from app.config import settings
from app.core.exceptions import ProviderError
from app.services.providers.translation.base import BaseTranslationProvider, TranslationSegment

_SYSTEM_PROMPT = (
    "You are a professional dubbing translator. You will receive a JSON array of "
    "conversation segments with speaker labels and timestamps. Translate the `text` "
    "field of every segment into {target_language}, preserving tone, register, and "
    "conversational flow across the whole exchange (not each line in isolation). "
    "Keep translations natural for spoken dubbing (concise enough to roughly match "
    "the original timing). Respond with ONLY a JSON array, same order, each object "
    "as {{\"translated_text\": \"...\"}}  - no prose, no markdown fences."
)


class OpenAITranslationProvider(BaseTranslationProvider):
    name = "openai"

    def translate_segments(
        self, segments: list[dict], source_language: str, target_language: str
    ) -> list[TranslationSegment]:
        if not settings.OPENAI_API_KEY:
            raise ProviderError("OPENAI_API_KEY not configured")
        from openai import OpenAI

        client = OpenAI(api_key=settings.OPENAI_API_KEY)
        payload = [{"speaker": s["speaker_label"], "text": s["text"]} for s in segments]

        resp = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": _SYSTEM_PROMPT.format(target_language=target_language)},
                {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
            ],
            temperature=0.3,
        )
        try:
            translations = json.loads(resp.choices[0].message.content)
        except (json.JSONDecodeError, IndexError) as e:
            raise ProviderError(f"OpenAI returned unparseable translation output: {e}")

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

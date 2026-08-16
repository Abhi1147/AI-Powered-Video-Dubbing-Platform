"""Anthropic Claude translation provider."""
import json

from app.config import settings
from app.core.exceptions import ProviderError
from app.services.providers.translation.base import BaseTranslationProvider, TranslationSegment

_PROMPT = (
    "Translate the `text` field of every segment below into {target_language}, preserving "
    "tone, register and conversational flow across the whole exchange. Keep translations "
    "concise enough for spoken dubbing. Respond with ONLY a JSON array (same order), each "
    "item as {{\"translated_text\": \"...\"}}.\n\nSegments:\n{segments}"
)


class ClaudeTranslationProvider(BaseTranslationProvider):
    name = "claude"

    def translate_segments(
        self, segments: list[dict], source_language: str, target_language: str
    ) -> list[TranslationSegment]:
        if not settings.ANTHROPIC_API_KEY:
            raise ProviderError("ANTHROPIC_API_KEY not configured")
        import anthropic

        client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)
        payload = [{"speaker": s["speaker_label"], "text": s["text"]} for s in segments]

        resp = client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=4096,
            messages=[
                {
                    "role": "user",
                    "content": _PROMPT.format(
                        target_language=target_language,
                        segments=json.dumps(payload, ensure_ascii=False),
                    ),
                }
            ],
        )
        text = "".join(block.text for block in resp.content if block.type == "text")
        try:
            translations = json.loads(text)
        except json.JSONDecodeError as e:
            raise ProviderError(f"Claude returned unparseable translation output: {e}")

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

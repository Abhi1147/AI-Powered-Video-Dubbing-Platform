"""Translation provider abstraction (Requirement #10)."""
from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class TranslationSegment:
    speaker_label: str
    start: float
    end: float
    source_text: str
    translated_text: str


class BaseTranslationProvider(ABC):
    name: str = "base"

    @abstractmethod
    def translate_segments(
        self, segments: list[dict], source_language: str, target_language: str
    ) -> list[TranslationSegment]:
        """
        Translate a list of {speaker_label, start, end, text} dicts.

        Providers should translate with the surrounding conversation as
        context (not segment-in-isolation) to preserve tone and flow -
        see the OpenAI/Claude implementations, which pass the full
        transcript to the model in one call and ask for aligned output.
        """
        raise NotImplementedError

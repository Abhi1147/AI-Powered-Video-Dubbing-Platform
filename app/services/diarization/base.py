from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class DiarizedSegment:
    speaker_label: str
    start: float
    end: float


class BaseDiarizer(ABC):
    name: str = "base"

    @abstractmethod
    def diarize(self, audio_path: str) -> list[DiarizedSegment]:
        raise NotImplementedError

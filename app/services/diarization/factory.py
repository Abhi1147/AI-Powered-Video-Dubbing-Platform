import os

from app.config import settings
from app.core.logging_config import get_logger
from app.services.diarization.base import BaseDiarizer
from app.services.diarization.mock_diarizer import MockDiarizer
from app.services.diarization.pyannote_diarizer import PyannoteDiarizer

logger = get_logger(__name__)


def get_diarizer(name: str | None = None) -> BaseDiarizer:
    name = (name or settings.DIARIZATION_PROVIDER).lower()
    if name == "pyannote" and os.getenv("HUGGINGFACE_TOKEN"):
        return PyannoteDiarizer()
    if name == "pyannote":
        logger.warning("diarization_provider_missing_credentials_fallback_to_mock")
    return MockDiarizer()

"""TTS provider factory (Requirement #10)."""
from app.config import settings
from app.core.logging_config import get_logger
from app.services.providers.tts.azure_provider import AzureTTSProvider
from app.services.providers.tts.base import BaseTTSProvider
from app.services.providers.tts.coqui_provider import CoquiTTSProvider
from app.services.providers.tts.elevenlabs_provider import ElevenLabsTTSProvider
from app.services.providers.tts.mock_provider import MockTTSProvider

logger = get_logger(__name__)

_REGISTRY = {
    "elevenlabs": lambda: ElevenLabsTTSProvider(),
    "azure": lambda: AzureTTSProvider(),
    "coqui": lambda: CoquiTTSProvider(),
    "mock": lambda: MockTTSProvider(),
}

_CREDENTIAL_CHECK = {
    "elevenlabs": lambda: bool(settings.ELEVENLABS_API_KEY),
    "azure": lambda: bool(settings.AZURE_SPEECH_KEY),
}


def get_tts_provider(name: str | None = None) -> BaseTTSProvider:
    name = (name or settings.TTS_PROVIDER).lower()
    check = _CREDENTIAL_CHECK.get(name)
    if check is not None and not check():
        logger.warning("tts_provider_missing_credentials_fallback_to_mock", requested=name)
        return _REGISTRY["mock"]()
    factory = _REGISTRY.get(name, _REGISTRY["mock"])
    return factory()


def get_tts_fallback_chain() -> list[BaseTTSProvider]:
    return [get_tts_provider(n) for n in settings.TTS_FALLBACK_CHAIN] or [get_tts_provider()]

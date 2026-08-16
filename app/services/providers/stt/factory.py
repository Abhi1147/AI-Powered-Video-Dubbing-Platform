"""
Provider factory (Requirement #10 bonus - provider abstraction layer).

Reads STT_PROVIDER from configuration and returns the correct implementation.
Falls back to the mock provider when a provider is selected but has no
credentials configured, so the app always boots and runs in dev/CI.
"""
from app.config import settings
from app.core.logging_config import get_logger
from app.services.providers.stt.assemblyai_provider import AssemblyAISTTProvider
from app.services.providers.stt.base import BaseSTTProvider
from app.services.providers.stt.deepgram_provider import DeepgramSTTProvider
from app.services.providers.stt.mock_provider import MockSTTProvider
from app.services.providers.stt.whisper_provider import WhisperSTTProvider

logger = get_logger(__name__)

_REGISTRY = {
    "whisper": lambda: WhisperSTTProvider(),
    "deepgram": lambda: DeepgramSTTProvider(),
    "assemblyai": lambda: AssemblyAISTTProvider(),
    "mock": lambda: MockSTTProvider(),
}

_CREDENTIAL_CHECK = {
    "deepgram": lambda: bool(settings.DEEPGRAM_API_KEY),
    "assemblyai": lambda: bool(settings.ASSEMBLYAI_API_KEY),
}


def get_stt_provider(name: str | None = None) -> BaseSTTProvider:
    name = (name or settings.STT_PROVIDER).lower()
    check = _CREDENTIAL_CHECK.get(name)
    if check is not None and not check():
        logger.warning("stt_provider_missing_credentials_fallback_to_mock", requested=name)
        return _REGISTRY["mock"]()
    factory = _REGISTRY.get(name, _REGISTRY["mock"])
    return factory()


def get_stt_fallback_chain() -> list[BaseSTTProvider]:
    """Bonus: model fallback mechanism - list of providers tried in order."""
    return [get_stt_provider(n) for n in settings.STT_FALLBACK_CHAIN] or [get_stt_provider()]

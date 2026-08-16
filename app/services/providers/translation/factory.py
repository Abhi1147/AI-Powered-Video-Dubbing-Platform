"""Translation provider factory (Requirement #10)."""
from app.config import settings
from app.core.logging_config import get_logger
from app.services.providers.translation.base import BaseTranslationProvider
from app.services.providers.translation.claude_provider import ClaudeTranslationProvider
from app.services.providers.translation.deepl_provider import DeepLTranslationProvider
from app.services.providers.translation.gemini_provider import GeminiTranslationProvider
from app.services.providers.translation.mock_provider import MockTranslationProvider
from app.services.providers.translation.openai_provider import OpenAITranslationProvider

logger = get_logger(__name__)

_REGISTRY = {
    "openai": lambda: OpenAITranslationProvider(),
    "claude": lambda: ClaudeTranslationProvider(),
    "deepl": lambda: DeepLTranslationProvider(),
    "gemini": lambda: GeminiTranslationProvider(),
    "mock": lambda: MockTranslationProvider(),
}

_CREDENTIAL_CHECK = {
    "openai": lambda: bool(settings.OPENAI_API_KEY),
    "claude": lambda: bool(settings.ANTHROPIC_API_KEY),
    "deepl": lambda: bool(settings.DEEPL_API_KEY),
    "gemini": lambda: bool(settings.GEMINI_API_KEY),
}


def get_translation_provider(name: str | None = None) -> BaseTranslationProvider:
    name = (name or settings.TRANSLATION_PROVIDER).lower()
    check = _CREDENTIAL_CHECK.get(name)
    if check is not None and not check():
        logger.warning("translation_provider_missing_credentials_fallback_to_mock", requested=name)
        return _REGISTRY["mock"]()
    factory = _REGISTRY.get(name, _REGISTRY["mock"])
    return factory()


def get_translation_fallback_chain() -> list[BaseTranslationProvider]:
    return [get_translation_provider(n) for n in settings.TRANSLATION_FALLBACK_CHAIN] or [
        get_translation_provider()
    ]

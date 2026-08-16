"""Providers fall back to the mock implementation when credentials are
missing, so the pipeline can always run end-to-end in CI/dev."""
from app.services.providers.stt.factory import get_stt_provider
from app.services.providers.stt.mock_provider import MockSTTProvider
from app.services.providers.translation.factory import get_translation_provider
from app.services.providers.translation.mock_provider import MockTranslationProvider
from app.services.providers.tts.factory import get_tts_provider
from app.services.providers.tts.mock_provider import MockTTSProvider


def test_stt_factory_falls_back_to_mock_without_credentials(monkeypatch):
    from app import config as config_module

    monkeypatch.setattr(config_module.settings, "DEEPGRAM_API_KEY", None)
    provider = get_stt_provider("deepgram")
    assert isinstance(provider, MockSTTProvider)


def test_translation_factory_falls_back_to_mock_without_credentials(monkeypatch):
    from app import config as config_module

    monkeypatch.setattr(config_module.settings, "OPENAI_API_KEY", None)
    provider = get_translation_provider("openai")
    assert isinstance(provider, MockTranslationProvider)


def test_tts_factory_falls_back_to_mock_without_credentials(monkeypatch):
    from app import config as config_module

    monkeypatch.setattr(config_module.settings, "ELEVENLABS_API_KEY", None)
    provider = get_tts_provider("elevenlabs")
    assert isinstance(provider, MockTTSProvider)


def test_mock_translation_provider_translates_all_segments():
    provider = MockTranslationProvider()
    segments = [
        {"speaker_label": "SPEAKER_00", "start": 0.0, "end": 2.0, "text": "hello"},
        {"speaker_label": "SPEAKER_01", "start": 2.0, "end": 4.0, "text": "world"},
    ]
    result = provider.translate_segments(segments, "en", "es")
    assert len(result) == 2
    assert all(r.translated_text.startswith("[es]") for r in result)

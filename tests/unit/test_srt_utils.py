from app.utils.srt_utils import build_srt


def test_build_srt_produces_correct_number_of_entries():
    segments = [
        {"start": 0.0, "end": 1.5, "speaker_label": "SPEAKER_00", "translated_text": "Hola"},
        {"start": 1.5, "end": 3.0, "speaker_label": "SPEAKER_01", "translated_text": "Mundo"},
    ]
    subs = build_srt(segments)
    assert len(subs) == 2
    assert "SPEAKER_00" in subs[0].text
    assert "Hola" in subs[0].text


def test_build_srt_falls_back_to_source_text_when_translation_missing():
    segments = [{"start": 0.0, "end": 1.0, "speaker_label": "SPEAKER_00", "source_text": "hi"}]
    subs = build_srt(segments, text_field="translated_text")
    assert "hi" in subs[0].text

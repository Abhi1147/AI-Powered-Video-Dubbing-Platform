"""Subtitle (.srt) generation - Requirement #7."""
import pysrt


def _format_ts(seconds: float) -> pysrt.SubRipTime:
    ms = int(round(seconds * 1000))
    h, rem = divmod(ms, 3600_000)
    m, rem = divmod(rem, 60_000)
    s, ms = divmod(rem, 1000)
    return pysrt.SubRipTime(hours=h, minutes=m, seconds=s, milliseconds=ms)


def build_srt(segments: list[dict], text_field: str = "translated_text") -> pysrt.SubRipFile:
    """segments: list of {start, end, speaker_label, translated_text | source_text}."""
    subs = pysrt.SubRipFile()
    for i, seg in enumerate(segments, start=1):
        text = seg.get(text_field) or seg.get("source_text", "")
        item = pysrt.SubRipItem(
            index=i,
            start=_format_ts(seg["start"]),
            end=_format_ts(seg["end"]),
            text=f"[{seg['speaker_label']}] {text}",
        )
        subs.append(item)
    return subs


def save_srt(segments: list[dict], output_path: str, text_field: str = "translated_text") -> str:
    subs = build_srt(segments, text_field=text_field)
    subs.save(output_path, encoding="utf-8")
    return output_path

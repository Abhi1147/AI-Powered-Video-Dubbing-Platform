"""
Pipeline orchestrator (Requirements #2-#7, #15).

Stages:
    1. Extract audio from source video
    2. Diarize speakers
    3. Transcribe (STT), aligned to speaker segments
    4. Translate transcript (per target language)
    5. Synthesize dubbed voice per segment (voice-cloned per speaker)
    6. Time-align + concatenate + mux into final dubbed video
    7. Generate SRT + persist transcript/results

Each stage is wrapped with structured logging, metrics, and a retry-aware
exception boundary so partial failures are isolated (Requirement #15 -
Fault Tolerance) and don't corrupt already-completed stages - the Job row
tracks `current_stage` and `progress_percent` so a retry can (in a fuller
implementation) resume from the last successful stage rather than restart
from scratch.
"""
import os
import time
import uuid

from sqlalchemy.orm import Session

from app.core.exceptions import ProviderError
from app.core.logging_config import get_logger
from app.core.metrics import PROVIDER_CALLS, PROVIDER_LATENCY, STAGE_DURATION
from app.models.job import Job, JobStatus
from app.models.speaker import Speaker
from app.models.transcript import TranscriptSegment as TranscriptSegmentModel
from app.services.diarization.factory import get_diarizer
from app.services.providers.stt.factory import get_stt_fallback_chain
from app.services.providers.translation.factory import get_translation_fallback_chain
from app.services.providers.tts.factory import get_tts_fallback_chain
from app.services.storage.factory import get_storage
from app.utils.ffmpeg_utils import (
    concat_audio_segments,
    extract_audio,
    mux_video_with_audio,
    pad_or_trim_segment,
    time_stretch_to_duration,
)
from app.utils.srt_utils import save_srt

logger = get_logger(__name__)


def _call_with_fallback(providers, method_name, *args, provider_type="unknown", **kwargs):
    """Try each provider in the fallback chain in order (bonus: automatic
    model fallback). Records metrics per attempt."""
    last_error = None
    for provider in providers:
        start = time.time()
        try:
            result = getattr(provider, method_name)(*args, **kwargs)
            PROVIDER_CALLS.labels(provider_type, provider.name, "success").inc()
            PROVIDER_LATENCY.labels(provider_type, provider.name).observe(time.time() - start)
            return result, provider.name
        except Exception as e:  # noqa: BLE001 - deliberately broad: any provider failure triggers fallback
            PROVIDER_CALLS.labels(provider_type, provider.name, "failure").inc()
            logger.warning("provider_call_failed", provider=provider.name, type=provider_type, error=str(e))
            last_error = e
            continue
    raise ProviderError(f"All {provider_type} providers failed. Last error: {last_error}")


class PipelineOrchestrator:
    def __init__(self, db: Session, job: Job, workdir: str):
        self.db = db
        self.job = job
        self.workdir = workdir
        self.storage = get_storage()
        os.makedirs(self.workdir, exist_ok=True)

    def _update_stage(self, status: JobStatus, stage: str, progress: int):
        self.job.status = status
        self.job.current_stage = stage
        self.job.progress_percent = progress
        self.db.commit()
        logger.info("job_stage_update", job_id=str(self.job.id), stage=stage, progress=progress)

    def run(self):
        video_local = os.path.join(self.workdir, "source_video")
        self.storage.download(self.job.source_storage_key, video_local)

        audio_local = os.path.join(self.workdir, "source_audio.wav")
        with STAGE_DURATION.labels("extract_audio").time():
            extract_audio(video_local, audio_local)

        # ---- Stage: Diarization ----
        self._update_stage(JobStatus.DIARIZING, "diarization", 10)
        with STAGE_DURATION.labels("diarization").time():
            diarizer = get_diarizer()
            diarized = diarizer.diarize(audio_local)
        diarized_dicts = [{"speaker_label": d.speaker_label, "start": d.start, "end": d.end} for d in diarized]
        self._persist_speakers(diarized_dicts)

        # ---- Stage: Transcription ----
        self._update_stage(JobStatus.TRANSCRIBING, "transcription", 30)
        with STAGE_DURATION.labels("transcription").time():
            stt_result, stt_used = _call_with_fallback(
                get_stt_fallback_chain(), "transcribe", audio_local, diarized_dicts, provider_type="stt"
            )
        self.job.stt_provider_used = stt_used
        self.job.source_language = self.job.source_language or stt_result.detected_language
        self.db.commit()

        base_segments = [
            {
                "speaker_label": s.speaker_label,
                "start": s.start,
                "end": s.end,
                "text": s.text,
            }
            for s in stt_result.segments
        ]

        # ---- Stage: Translation (per target language) ----
        self._update_stage(JobStatus.TRANSLATING, "translation", 50)
        all_translations = {}
        with STAGE_DURATION.labels("translation").time():
            for target_lang in self.job.target_languages:
                translated, translation_used = _call_with_fallback(
                    get_translation_fallback_chain(),
                    "translate_segments",
                    base_segments,
                    self.job.source_language,
                    target_lang,
                    provider_type="translation",
                )
                all_translations[target_lang] = translated
                self.job.translation_provider_used = translation_used
        self._persist_transcript(base_segments, all_translations)

        # ---- Stage: Voice synthesis + A/V sync (per target language) ----
        self._update_stage(JobStatus.SYNTHESIZING_VOICE, "voice_synthesis", 70)
        result_keys = {"transcript": None, "dubbed_videos": {}, "subtitles": {}}
        tts_chain = get_tts_fallback_chain()

        for target_lang, translated_segments in all_translations.items():
            seg_audio_paths = []
            for i, seg in enumerate(translated_segments):
                out_path = os.path.join(self.workdir, f"seg_{target_lang}_{i}.wav")
                voice_id, tts_used = _call_with_fallback(
                    tts_chain, "get_or_create_voice", seg.speaker_label, None, provider_type="tts"
                )
                self.job.tts_provider_used = tts_used
                target_duration = seg.end - seg.start
                synth, _ = _call_with_fallback(
                    tts_chain,
                    "synthesize",
                    seg.translated_text,
                    voice_id,
                    target_duration,
                    out_path,
                    provider_type="tts",
                )
                stretched_path = os.path.join(self.workdir, f"seg_{target_lang}_{i}_stretched.wav")
                time_stretch_to_duration(synth.audio_path, stretched_path, target_duration)
                aligned_path = os.path.join(self.workdir, f"seg_{target_lang}_{i}_aligned.wav")
                pad_or_trim_segment(stretched_path, aligned_path, target_duration)
                seg_audio_paths.append(aligned_path)

            # ---- Stage: A/V sync + mux ----
            self._update_stage(JobStatus.SYNCING_AV, f"av_sync_{target_lang}", 85)
            dubbed_audio_path = os.path.join(self.workdir, f"dubbed_audio_{target_lang}.wav")
            concat_audio_segments(seg_audio_paths, dubbed_audio_path)

            dubbed_video_path = os.path.join(self.workdir, f"dubbed_video_{target_lang}.mp4")
            mux_video_with_audio(video_local, dubbed_audio_path, dubbed_video_path)

            video_key = f"jobs/{self.job.id}/dubbed_{target_lang}.mp4"
            self.storage.upload(dubbed_video_path, video_key)
            result_keys["dubbed_videos"][target_lang] = video_key

            srt_path = os.path.join(self.workdir, f"subs_{target_lang}.srt")
            srt_segments = [
                {
                    "start": s.start,
                    "end": s.end,
                    "speaker_label": s.speaker_label,
                    "translated_text": s.translated_text,
                }
                for s in translated_segments
            ]
            save_srt(srt_segments, srt_path)
            srt_key = f"jobs/{self.job.id}/subs_{target_lang}.srt"
            self.storage.upload(srt_path, srt_key)
            result_keys["subtitles"][target_lang] = srt_key

        self.job.result_storage_keys = result_keys
        self._update_stage(JobStatus.COMPLETED, "completed", 100)
        self.job.completed_at = __import__("datetime").datetime.utcnow()
        self.db.commit()

    def _persist_speakers(self, diarized_dicts: list[dict]):
        totals: dict[str, float] = {}
        counts: dict[str, int] = {}
        for d in diarized_dicts:
            totals[d["speaker_label"]] = totals.get(d["speaker_label"], 0) + (d["end"] - d["start"])
            counts[d["speaker_label"]] = counts.get(d["speaker_label"], 0) + 1
        for label, total in totals.items():
            self.db.add(
                Speaker(
                    id=uuid.uuid4(),
                    job_id=self.job.id,
                    label=label,
                    total_speaking_seconds=total,
                    segment_count=counts[label],
                )
            )
        self.db.commit()

    def _persist_transcript(self, base_segments: list[dict], all_translations: dict):
        # Use the first target language's translations for the stored row per
        # segment when multiple languages exist; full per-language text is
        # also available via the downloadable SRT/transcript files.
        first_lang = next(iter(all_translations), None)
        translations_by_lang = all_translations.get(first_lang, []) if first_lang else []
        for i, seg in enumerate(base_segments):
            translated_text = translations_by_lang[i].translated_text if i < len(translations_by_lang) else None
            self.db.add(
                TranscriptSegmentModel(
                    id=uuid.uuid4(),
                    job_id=self.job.id,
                    speaker_label=seg["speaker_label"],
                    start_seconds=seg["start"],
                    end_seconds=seg["end"],
                    source_text=seg["text"],
                    translated_text=translated_text,
                    target_language=first_lang,
                )
            )
        self.db.commit()

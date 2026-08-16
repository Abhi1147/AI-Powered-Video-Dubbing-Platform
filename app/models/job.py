import enum
import uuid

from sqlalchemy import Column, DateTime, Enum, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID

from app.db.base import Base


class JobStatus(str, enum.Enum):
    UPLOADED = "uploaded"
    QUEUED = "queued"
    DIARIZING = "diarizing"
    TRANSCRIBING = "transcribing"
    TRANSLATING = "translating"
    SYNTHESIZING_VOICE = "synthesizing_voice"
    SYNCING_AV = "syncing_av"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class Job(Base):
    __tablename__ = "jobs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    status = Column(Enum(JobStatus), nullable=False, default=JobStatus.UPLOADED, index=True)

    source_filename = Column(String, nullable=False)
    source_storage_key = Column(String, nullable=False)
    source_language = Column(String, nullable=True)  # auto-detected if null
    target_languages = Column(JSONB, nullable=False, default=list)

    duration_seconds = Column(Integer, nullable=True)
    file_size_bytes = Column(Integer, nullable=True)

    current_stage = Column(String, nullable=True)
    progress_percent = Column(Integer, nullable=False, default=0)
    retry_attempts = Column(Integer, nullable=False, default=0)

    error_message = Column(Text, nullable=True)
    result_storage_keys = Column(JSONB, nullable=False, default=dict)  # {"dubbed_video": "...", "srt": {...}}

    stt_provider_used = Column(String, nullable=True)
    translation_provider_used = Column(String, nullable=True)
    tts_provider_used = Column(String, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    completed_at = Column(DateTime(timezone=True), nullable=True)

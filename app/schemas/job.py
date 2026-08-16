import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class JobCreateResponse(BaseModel):
    job_id: uuid.UUID
    status: str
    message: str = "Video uploaded and queued for processing"


class SpeakerOut(BaseModel):
    label: str
    total_speaking_seconds: float
    segment_count: int

    class Config:
        from_attributes = True


class JobStatusResponse(BaseModel):
    job_id: uuid.UUID
    status: str
    current_stage: Optional[str] = None
    progress_percent: int
    retry_attempts: int
    error_message: Optional[str] = None
    source_language: Optional[str] = None
    target_languages: list[str] = Field(default_factory=list)
    speakers: list[SpeakerOut] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime
    completed_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class TranscriptSegmentOut(BaseModel):
    speaker_label: str
    start_seconds: float
    end_seconds: float
    source_text: str
    translated_text: Optional[str] = None
    target_language: Optional[str] = None

    class Config:
        from_attributes = True


class TranscriptResponse(BaseModel):
    job_id: uuid.UUID
    segments: list[TranscriptSegmentOut]


class ErrorResponse(BaseModel):
    error_code: str
    message: str
    details: dict = Field(default_factory=dict)

import uuid

from sqlalchemy import Column, Float, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import UUID

from app.db.base import Base


class TranscriptSegment(Base):
    __tablename__ = "transcript_segments"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    job_id = Column(UUID(as_uuid=True), ForeignKey("jobs.id", ondelete="CASCADE"), index=True, nullable=False)
    speaker_label = Column(String, nullable=False)

    start_seconds = Column(Float, nullable=False)
    end_seconds = Column(Float, nullable=False)

    source_text = Column(Text, nullable=False)
    translated_text = Column(Text, nullable=True)
    target_language = Column(String, nullable=True)

    dubbed_audio_key = Column(String, nullable=True)  # storage key for this segment's synthesized audio

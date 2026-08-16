import uuid

from sqlalchemy import Column, Float, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import UUID

from app.db.base import Base


class Speaker(Base):
    __tablename__ = "speakers"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    job_id = Column(UUID(as_uuid=True), ForeignKey("jobs.id", ondelete="CASCADE"), index=True, nullable=False)

    label = Column(String, nullable=False)  # e.g. "SPEAKER_00"
    total_speaking_seconds = Column(Float, nullable=False, default=0)
    segment_count = Column(Integer, nullable=False, default=0)
    voice_profile_key = Column(String, nullable=True)  # storage key for cloned-voice reference sample
    assigned_tts_voice_id = Column(String, nullable=True)  # provider-specific voice id used for dubbing

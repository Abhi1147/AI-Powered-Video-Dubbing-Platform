import uuid

from sqlalchemy import Column, DateTime, ForeignKey, String, Text, func
from sqlalchemy.dialects.postgresql import UUID

from app.db.base import Base


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    job_id = Column(UUID(as_uuid=True), ForeignKey("jobs.id", ondelete="CASCADE"), index=True, nullable=True)

    event = Column(String, nullable=False)  # e.g. "job.created", "stage.failed", "job.retried"
    detail = Column(Text, nullable=True)
    actor = Column(String, nullable=True)  # api | worker | user:<id>

    created_at = Column(DateTime(timezone=True), server_default=func.now())

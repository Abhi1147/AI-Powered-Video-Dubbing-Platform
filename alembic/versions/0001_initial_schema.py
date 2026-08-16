"""initial schema

Revision ID: 0001
Revises:
Create Date: 2026-08-17
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

job_status_enum = postgresql.ENUM(
    "uploaded", "queued", "diarizing", "transcribing", "translating",
    "synthesizing_voice", "syncing_av", "completed", "failed", "cancelled",
    name="jobstatus",
)


def upgrade() -> None:
    job_status_enum.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("status", job_status_enum, nullable=False),
        sa.Column("source_filename", sa.String, nullable=False),
        sa.Column("source_storage_key", sa.String, nullable=False),
        sa.Column("source_language", sa.String, nullable=True),
        sa.Column("target_languages", postgresql.JSONB, nullable=False),
        sa.Column("duration_seconds", sa.Integer, nullable=True),
        sa.Column("file_size_bytes", sa.Integer, nullable=True),
        sa.Column("current_stage", sa.String, nullable=True),
        sa.Column("progress_percent", sa.Integer, nullable=False),
        sa.Column("retry_attempts", sa.Integer, nullable=False),
        sa.Column("error_message", sa.Text, nullable=True),
        sa.Column("result_storage_keys", postgresql.JSONB, nullable=False),
        sa.Column("stt_provider_used", sa.String, nullable=True),
        sa.Column("translation_provider_used", sa.String, nullable=True),
        sa.Column("tts_provider_used", sa.String, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_jobs_status", "jobs", ["status"])

    op.create_table(
        "speakers",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("job_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("jobs.id", ondelete="CASCADE")),
        sa.Column("label", sa.String, nullable=False),
        sa.Column("total_speaking_seconds", sa.Float, nullable=False),
        sa.Column("segment_count", sa.Integer, nullable=False),
        sa.Column("voice_profile_key", sa.String, nullable=True),
        sa.Column("assigned_tts_voice_id", sa.String, nullable=True),
    )
    op.create_index("ix_speakers_job_id", "speakers", ["job_id"])

    op.create_table(
        "transcript_segments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("job_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("jobs.id", ondelete="CASCADE")),
        sa.Column("speaker_label", sa.String, nullable=False),
        sa.Column("start_seconds", sa.Float, nullable=False),
        sa.Column("end_seconds", sa.Float, nullable=False),
        sa.Column("source_text", sa.Text, nullable=False),
        sa.Column("translated_text", sa.Text, nullable=True),
        sa.Column("target_language", sa.String, nullable=True),
        sa.Column("dubbed_audio_key", sa.String, nullable=True),
    )
    op.create_index("ix_transcript_segments_job_id", "transcript_segments", ["job_id"])

    op.create_table(
        "audit_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("job_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("jobs.id", ondelete="CASCADE"), nullable=True),
        sa.Column("event", sa.String, nullable=False),
        sa.Column("detail", sa.Text, nullable=True),
        sa.Column("actor", sa.String, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_audit_logs_job_id", "audit_logs", ["job_id"])


def downgrade() -> None:
    op.drop_table("audit_logs")
    op.drop_table("transcript_segments")
    op.drop_table("speakers")
    op.drop_table("jobs")
    job_status_enum.drop(op.get_bind(), checkfirst=True)

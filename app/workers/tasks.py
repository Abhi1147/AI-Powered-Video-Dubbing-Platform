"""Celery tasks (Requirement #11, #15 - retries and fault tolerance)."""
import shutil
import tempfile
import uuid

from celery import states
from celery.exceptions import SoftTimeLimitExceeded

from app.config import settings
from app.core.exceptions import AppError
from app.core.logging_config import get_logger
from app.core.metrics import JOBS_COMPLETED
from app.db.session import SessionLocal
from app.models.audit_log import AuditLog
from app.models.job import Job, JobStatus
from app.services.pipeline.orchestrator import PipelineOrchestrator
from app.workers.celery_app import celery_app

logger = get_logger(__name__)


@celery_app.task(
    bind=True,
    name="app.workers.tasks.process_dubbing_job",
    max_retries=settings.RETRY_COUNT,
    default_retry_delay=settings.RETRY_BACKOFF_SECONDS,
)
def process_dubbing_job(self, job_id: str):
    db = SessionLocal()
    workdir = tempfile.mkdtemp(prefix=f"dub_{job_id}_")
    try:
        job = db.query(Job).filter(Job.id == uuid.UUID(job_id)).one_or_none()
        if job is None:
            logger.error("job_not_found_in_worker", job_id=job_id)
            return

        if job.status == JobStatus.CANCELLED:
            logger.info("job_skipped_cancelled", job_id=job_id)
            return

        job.status = JobStatus.QUEUED
        db.commit()

        orchestrator = PipelineOrchestrator(db=db, job=job, workdir=workdir)
        orchestrator.run()

        db.add(AuditLog(job_id=job.id, event="job.completed", actor="worker"))
        db.commit()
        JOBS_COMPLETED.labels(status="completed").inc()

    except SoftTimeLimitExceeded:
        _mark_failed(db, job_id, "Processing timed out")
        JOBS_COMPLETED.labels(status="timeout").inc()
        raise
    except AppError as e:
        _handle_retryable_failure(self, db, job_id, str(e))
    except Exception as e:  # noqa: BLE001
        _handle_retryable_failure(self, db, job_id, f"Unexpected error: {e}")
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
        db.close()


def _handle_retryable_failure(task_self, db, job_id: str, message: str):
    job = db.query(Job).filter(Job.id == uuid.UUID(job_id)).one_or_none()
    if job is None:
        return
    job.retry_attempts += 1
    job.error_message = message
    db.commit()
    db.add(AuditLog(job_id=job.id, event="stage.failed", detail=message, actor="worker"))
    db.commit()

    if job.retry_attempts <= settings.RETRY_COUNT:
        logger.warning("job_retry_scheduled", job_id=job_id, attempt=job.retry_attempts, error=message)
        raise task_self.retry(exc=Exception(message))
    else:
        _mark_failed(db, job_id, message)
        JOBS_COMPLETED.labels(status="failed").inc()


def _mark_failed(db, job_id: str, message: str):
    job = db.query(Job).filter(Job.id == uuid.UUID(job_id)).one_or_none()
    if job:
        job.status = JobStatus.FAILED
        job.error_message = message
        db.commit()
        logger.error("job_failed_permanently", job_id=job_id, error=message)

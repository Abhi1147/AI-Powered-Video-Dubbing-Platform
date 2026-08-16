"""Retry / cancel processing endpoints (Requirement #8)."""
import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.exceptions import JobNotFoundError, JobStateError
from app.db.session import get_db
from app.models.audit_log import AuditLog
from app.models.job import Job, JobStatus
from app.workers.tasks import process_dubbing_job

router = APIRouter()


@router.post("/jobs/{job_id}/retry")
def retry_job(job_id: uuid.UUID, db: Session = Depends(get_db), user=Depends(get_current_user)):
    job = db.query(Job).filter(Job.id == job_id).one_or_none()
    if job is None:
        raise JobNotFoundError(f"Job {job_id} not found")
    if job.status != JobStatus.FAILED:
        raise JobStateError(f"Only failed jobs can be retried (current status: {job.status.value})")

    job.status = JobStatus.QUEUED
    job.error_message = None
    db.add(AuditLog(job_id=job.id, event="job.retried", actor=f"user:{user.get('sub','anonymous')}"))
    db.commit()

    process_dubbing_job.delay(str(job.id))
    return {"job_id": str(job.id), "status": job.status.value}


@router.post("/jobs/{job_id}/cancel")
def cancel_job(job_id: uuid.UUID, db: Session = Depends(get_db), user=Depends(get_current_user)):
    job = db.query(Job).filter(Job.id == job_id).one_or_none()
    if job is None:
        raise JobNotFoundError(f"Job {job_id} not found")
    if job.status in (JobStatus.COMPLETED, JobStatus.FAILED, JobStatus.CANCELLED):
        raise JobStateError(f"Cannot cancel a job in status '{job.status.value}'")

    job.status = JobStatus.CANCELLED
    db.add(AuditLog(job_id=job.id, event="job.cancelled", actor=f"user:{user.get('sub','anonymous')}"))
    db.commit()
    # The Celery task checks job.status == CANCELLED at the top of each stage
    # boundary and exits early; for a hard-kill on an in-flight task, the
    # worker's task id could additionally be revoked via
    # celery_app.control.revoke(task_id, terminate=True).
    return {"job_id": str(job.id), "status": job.status.value}

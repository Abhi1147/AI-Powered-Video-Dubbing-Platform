"""Download endpoints for dubbed video / subtitles, and a generic storage-key
file server for the local storage backend (Requirement #7, #8, #13)."""
import os
import uuid

from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.config import settings
from app.core.exceptions import AppError, JobNotFoundError, JobStateError
from app.db.session import get_db
from app.models.job import Job, JobStatus
from app.services.storage.factory import get_storage

router = APIRouter()


def _get_completed_job(db: Session, job_id: uuid.UUID) -> Job:
    job = db.query(Job).filter(Job.id == job_id).one_or_none()
    if job is None:
        raise JobNotFoundError(f"Job {job_id} not found")
    if job.status != JobStatus.COMPLETED:
        raise JobStateError(f"Job is '{job.status.value}', not completed yet")
    return job


@router.get("/jobs/{job_id}/download/video")
def download_video(
    job_id: uuid.UUID, language: str, db: Session = Depends(get_db), user=Depends(get_current_user)
):
    job = _get_completed_job(db, job_id)
    key = job.result_storage_keys.get("dubbed_videos", {}).get(language)
    if not key:
        raise AppError(f"No dubbed video for language '{language}'", details={})
    return RedirectResponse(get_storage().get_url(key))


@router.get("/jobs/{job_id}/download/subtitles")
def download_subtitles(
    job_id: uuid.UUID, language: str, db: Session = Depends(get_db), user=Depends(get_current_user)
):
    job = _get_completed_job(db, job_id)
    key = job.result_storage_keys.get("subtitles", {}).get(language)
    if not key:
        raise AppError(f"No subtitles for language '{language}'", details={})
    return RedirectResponse(get_storage().get_url(key))


@router.get("/jobs/files/{key:path}")
def serve_local_file(key: str):
    """Only meaningful when STORAGE_PROVIDER=local; cloud backends redirect
    to a signed URL directly instead of routing through this endpoint."""
    path = os.path.join(settings.STORAGE_LOCAL_PATH, key)
    if not os.path.exists(path):
        raise JobNotFoundError("File not found")
    return FileResponse(path)

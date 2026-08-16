"""Job status + transcript retrieval endpoints (Requirement #8)."""
import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.exceptions import JobNotFoundError
from app.db.session import get_db
from app.models.job import Job
from app.models.speaker import Speaker
from app.models.transcript import TranscriptSegment
from app.schemas.job import JobStatusResponse, TranscriptResponse, TranscriptSegmentOut

router = APIRouter()


def _get_job_or_404(db: Session, job_id: uuid.UUID) -> Job:
    job = db.query(Job).filter(Job.id == job_id).one_or_none()
    if job is None:
        raise JobNotFoundError(f"Job {job_id} not found")
    return job


@router.get("/jobs/{job_id}/status", response_model=JobStatusResponse)
def get_status(job_id: uuid.UUID, db: Session = Depends(get_db), user=Depends(get_current_user)):
    job = _get_job_or_404(db, job_id)
    speakers = db.query(Speaker).filter(Speaker.job_id == job_id).all()
    resp = JobStatusResponse.model_validate(job)
    resp.speakers = speakers
    return resp


@router.get("/jobs/{job_id}/transcript", response_model=TranscriptResponse)
def get_transcript(job_id: uuid.UUID, db: Session = Depends(get_db), user=Depends(get_current_user)):
    job = _get_job_or_404(db, job_id)
    segments = (
        db.query(TranscriptSegment)
        .filter(TranscriptSegment.job_id == job_id)
        .order_by(TranscriptSegment.start_seconds)
        .all()
    )
    return TranscriptResponse(
        job_id=job.id, segments=[TranscriptSegmentOut.model_validate(s) for s in segments]
    )

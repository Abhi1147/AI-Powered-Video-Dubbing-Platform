"""Video upload endpoint (Requirement #1, #8)."""
import os
import tempfile
import uuid

from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy.orm import Session

from app.api.deps import enforce_rate_limit, get_current_user
from app.config import settings
from app.core.exceptions import FileTooLargeError
from app.core.logging_config import get_logger
from app.core.metrics import JOBS_CREATED
from app.db.session import get_db
from app.models.audit_log import AuditLog
from app.models.job import Job, JobStatus
from app.schemas.job import JobCreateResponse
from app.services.storage.factory import get_storage
from app.utils.validators import validate_video_duration
from app.core.security import validate_extension, validate_magic_bytes, validate_size
from app.workers.tasks import process_dubbing_job

router = APIRouter()
logger = get_logger(__name__)


@router.post("/upload", response_model=JobCreateResponse, dependencies=[Depends(enforce_rate_limit)])
async def upload_video(
    file: UploadFile = File(...),
    target_languages: str = Form(..., description="Comma-separated target language codes, e.g. 'es,fr'"),
    source_language: str | None = Form(default=None, description="Optional; auto-detected if omitted"),
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    ext = validate_extension(file.filename)

    header = await file.read(64)
    validate_magic_bytes(header, ext)
    await file.seek(0)

    tmp_path = os.path.join(tempfile.gettempdir(), f"upload_{uuid.uuid4()}.{ext}")
    size = 0
    with open(tmp_path, "wb") as f:
        while chunk := await file.read(1024 * 1024):
            size += len(chunk)
            if size > settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024:
                f.close()
                os.remove(tmp_path)
                raise FileTooLargeError(f"Upload exceeds {settings.MAX_UPLOAD_SIZE_MB}MB limit")
            f.write(chunk)

    validate_size(size)
    duration = validate_video_duration(tmp_path)

    job_id = uuid.uuid4()
    storage = get_storage()
    storage_key = f"jobs/{job_id}/source.{ext}"
    storage.upload(tmp_path, storage_key)
    os.remove(tmp_path)

    langs = [l.strip() for l in target_languages.split(",") if l.strip()]

    job = Job(
        id=job_id,
        status=JobStatus.UPLOADED,
        source_filename=file.filename,
        source_storage_key=storage_key,
        source_language=source_language,
        target_languages=langs,
        duration_seconds=int(duration),
        file_size_bytes=size,
    )
    db.add(job)
    db.add(AuditLog(job_id=job_id, event="job.created", actor=f"user:{user.get('sub', 'anonymous')}"))
    db.commit()

    JOBS_CREATED.inc()
    process_dubbing_job.delay(str(job_id))
    logger.info("job_created_and_queued", job_id=str(job_id), languages=langs, size_bytes=size)

    return JobCreateResponse(job_id=job_id, status=job.status.value)

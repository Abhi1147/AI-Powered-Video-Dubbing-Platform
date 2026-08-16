"""
Celery application (Requirement #11 - Scalable Processing Pipeline).

Workers are stateless and horizontally scalable - any number of worker
processes/pods can consume from the same queue (Requirement #12 - Auto
Scaling). See docs/ARCHITECTURE.md for the scaling strategy at 5 / 500 /
5000 concurrent-video load levels.
"""
from celery import Celery

from app.config import settings

celery_app = Celery(
    "dubbing_platform",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=["app.workers.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    task_track_started=True,
    task_time_limit=settings.PROCESSING_TIMEOUT_SECONDS,
    task_soft_time_limit=max(settings.PROCESSING_TIMEOUT_SECONDS - 30, 30),
    worker_prefetch_multiplier=1,  # fair dispatch across workers for long-running jobs
    task_acks_late=True,  # re-queue a job if a worker dies mid-processing
    task_reject_on_worker_lost=True,
    broker_transport_options={"visibility_timeout": settings.PROCESSING_TIMEOUT_SECONDS + 60},
    task_default_queue="dubbing_jobs",
    task_routes={
        "app.workers.tasks.process_dubbing_job": {"queue": "dubbing_jobs"},
    },
)

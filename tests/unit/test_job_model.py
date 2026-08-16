import uuid

from app.models.job import Job, JobStatus


def test_job_defaults(db_session):
    job = Job(
        id=uuid.uuid4(),
        source_filename="a.mp4",
        source_storage_key="jobs/x/source.mp4",
        target_languages=["es"],
    )
    db_session.add(job)
    db_session.commit()

    fetched = db_session.query(Job).first()
    assert fetched.status == JobStatus.UPLOADED
    assert fetched.progress_percent == 0
    assert fetched.retry_attempts == 0
    assert fetched.target_languages == ["es"]

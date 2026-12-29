from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.database.base import Base
from app.models.jobs import BackgroundJob
from app.repositories.jobs import JobRepository
from app.schemas.jobs import JobResponse
from app.services.jobs.errors import JobConflictError
from app.services.jobs.service import JobService
from app.services.jobs.worker import BackgroundJobWorker


@pytest.fixture
def job_session(tmp_path) -> Iterator[Session]:
    engine = create_engine(f"sqlite:///{tmp_path / 'jobs-test.db'}")
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as session:
        yield session
    engine.dispose()


def _job(key: str | None = None) -> BackgroundJob:
    return BackgroundJob(
        id=str(uuid4()),
        job_type="evaluation",
        status="pending",
        payload={"dataset_id": str(uuid4())},
        deduplication_key=key,
        progress=0,
        message="Queued",
    )


def test_active_deduplication_returns_existing_job(job_session: Session) -> None:
    repository = JobRepository()
    first, created = repository.create_or_get_active(
        job_session,
        _job("evaluation:request"),
    )
    duplicate, duplicate_created = repository.create_or_get_active(
        job_session,
        _job("evaluation:request"),
    )

    assert created
    assert not duplicate_created
    assert duplicate.id == first.id


def test_job_claim_progress_and_completion_lifecycle(job_session: Session) -> None:
    repository = JobRepository()
    queued, _ = repository.create_or_get_active(job_session, _job())

    running = repository.claim_next(job_session, "worker-1")
    assert running is not None
    assert running.id == queued.id
    assert running.status == "running"
    assert running.attempt_count == 1
    assert repository.update_progress(
        job_session,
        queued.id,
        "worker-1",
        progress=45,
        message="Scoring samples",
    )
    assert repository.finish(
        job_session,
        queued.id,
        "worker-1",
        status="completed",
        message="Operation completed.",
        result={
            "resource_type": "evaluation",
            "resource_id": str(uuid4()),
            "resource_status": "partial",
            "resource_url": "/api/v1/evaluations/123",
        },
        error_message=None,
    )

    finished = repository.get(job_session, queued.id)
    assert finished is not None
    assert finished.status == "completed"
    assert finished.progress == 100
    assert finished.result is not None
    assert finished.result["resource_status"] == "partial"


def test_pending_job_can_be_cancelled_but_running_job_cannot(
    job_session: Session,
) -> None:
    repository = JobRepository()
    queued, _ = repository.create_or_get_active(job_session, _job())
    service = JobService(repository=repository)

    cancelled = service.cancel(job_session, queued.id)
    assert cancelled.status == "cancelled"
    assert repository.claim_next(job_session, "worker-1") is None

    running, _ = repository.create_or_get_active(job_session, _job())
    repository.claim_next(job_session, "worker-1")
    with pytest.raises(JobConflictError, match="cannot be safely interrupted"):
        service.cancel(job_session, running.id)


def test_expired_running_job_is_failed_not_requeued(job_session: Session) -> None:
    repository = JobRepository()
    queued, _ = repository.create_or_get_active(job_session, _job())
    claimed = repository.claim_next(job_session, "worker-1")
    assert claimed is not None
    claimed.heartbeat_at = datetime.now(timezone.utc) - timedelta(hours=1)
    job_session.commit()

    failed_count = repository.fail_stale(
        job_session,
        stale_before=datetime.now(timezone.utc) - timedelta(minutes=1),
    )

    failed = repository.get(job_session, queued.id)
    assert failed_count == 1
    assert failed is not None
    assert failed.status == "failed"
    assert "partially completed" in failed.error_message
    assert repository.claim_next(job_session, "worker-2") is None


def test_worker_failure_is_persisted_without_leaking_exception_text(
    job_session: Session,
    caplog,
) -> None:
    repository = JobRepository()
    queued, _ = repository.create_or_get_active(job_session, _job())
    claimed = repository.claim_next(job_session, "test-worker")
    assert claimed is not None

    factory = sessionmaker(
        bind=job_session.get_bind(),
        expire_on_commit=False,
    )
    worker = BackgroundJobWorker(
        repository=repository,
        session_factory=factory,
    )
    worker.worker_id = "test-worker"
    def fail_dispatch(*args):
        del args
        raise RuntimeError("sensitive provider detail")

    worker._dispatch = fail_dispatch
    worker._execute(queued.id, "evaluation", {})

    job_session.expire_all()
    failed = repository.get(job_session, queued.id)
    assert failed is not None
    assert failed.status == "failed"
    assert failed.error_message == "Operation failed (RuntimeError)."
    assert "sensitive provider detail" not in caplog.text


def test_job_service_serializes_only_public_job_fields(job_session: Session) -> None:
    repository = JobRepository()
    job, _ = repository.create_or_get_active(job_session, _job())
    response = JobService(repository=repository).get(job_session, job.id)

    assert isinstance(response, JobResponse)
    assert "payload" not in response.model_dump()

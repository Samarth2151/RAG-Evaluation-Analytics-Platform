from datetime import datetime, timezone

from sqlalchemy import func, or_, select, update
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.models.jobs import BackgroundJob


class JobRepository:
    def create_or_get_active(
        self,
        session: Session,
        job: BackgroundJob,
    ) -> tuple[BackgroundJob, bool]:
        try:
            session.add(job)
            session.commit()
            session.refresh(job)
            return job, True
        except IntegrityError:
            session.rollback()
            if job.deduplication_key is None:
                raise
            existing = session.scalar(
                select(BackgroundJob).where(
                    BackgroundJob.deduplication_key == job.deduplication_key,
                    BackgroundJob.status.in_(("pending", "running")),
                )
            )
            if existing is None:
                raise
            return existing, False
        except SQLAlchemyError:
            session.rollback()
            raise

    def get(self, session: Session, job_id: str) -> BackgroundJob | None:
        return session.get(BackgroundJob, job_id)

    def list(
        self,
        session: Session,
        *,
        offset: int,
        limit: int,
    ) -> tuple[list[BackgroundJob], int]:
        items = list(
            session.scalars(
                select(BackgroundJob)
                .order_by(BackgroundJob.created_at.desc(), BackgroundJob.id)
                .offset(offset)
                .limit(limit)
            ).all()
        )
        total = session.scalar(select(func.count()).select_from(BackgroundJob)) or 0
        return items, total

    def claim_next(self, session: Session, worker_id: str) -> BackgroundJob | None:
        try:
            job_id = session.scalar(
                select(BackgroundJob.id)
                .where(BackgroundJob.status == "pending")
                .order_by(BackgroundJob.created_at, BackgroundJob.id)
                .limit(1)
            )
            if job_id is None:
                return None
            now = datetime.now(timezone.utc)
            claimed = session.execute(
                update(BackgroundJob)
                .where(
                    BackgroundJob.id == job_id,
                    BackgroundJob.status == "pending",
                )
                .values(
                    status="running",
                    progress=1,
                    message="Starting",
                    worker_id=worker_id,
                    started_at=now,
                    heartbeat_at=now,
                    attempt_count=BackgroundJob.attempt_count + 1,
                )
                .execution_options(synchronize_session=False)
            )
            session.commit()
            if claimed.rowcount != 1:
                return None
            session.expire_all()
            return session.get(BackgroundJob, job_id)
        except SQLAlchemyError:
            session.rollback()
            raise

    def update_progress(
        self,
        session: Session,
        job_id: str,
        worker_id: str,
        *,
        progress: int,
        message: str,
    ) -> bool:
        try:
            updated = session.execute(
                update(BackgroundJob)
                .where(
                    BackgroundJob.id == job_id,
                    BackgroundJob.status == "running",
                    BackgroundJob.worker_id == worker_id,
                )
                .values(
                    progress=max(0, min(99, progress)),
                    message=message[:255],
                    heartbeat_at=datetime.now(timezone.utc),
                )
                .execution_options(synchronize_session=False)
            )
            session.commit()
            session.expire_all()
            return updated.rowcount == 1
        except SQLAlchemyError:
            session.rollback()
            raise

    def heartbeat(
        self,
        session: Session,
        job_id: str,
        worker_id: str,
    ) -> bool:
        try:
            updated = session.execute(
                update(BackgroundJob)
                .where(
                    BackgroundJob.id == job_id,
                    BackgroundJob.status == "running",
                    BackgroundJob.worker_id == worker_id,
                )
                .values(heartbeat_at=datetime.now(timezone.utc))
                .execution_options(synchronize_session=False)
            )
            session.commit()
            session.expire_all()
            return updated.rowcount == 1
        except SQLAlchemyError:
            session.rollback()
            raise

    def finish(
        self,
        session: Session,
        job_id: str,
        worker_id: str,
        *,
        status: str,
        message: str,
        result: dict[str, object] | None,
        error_message: str | None,
    ) -> bool:
        try:
            updated = session.execute(
                update(BackgroundJob)
                .where(
                    BackgroundJob.id == job_id,
                    BackgroundJob.status == "running",
                    BackgroundJob.worker_id == worker_id,
                )
                .values(
                    status=status,
                    progress=100 if status == "completed" else BackgroundJob.progress,
                    message=message[:255],
                    result=result,
                    error_message=error_message[:2_000] if error_message else None,
                    completed_at=datetime.now(timezone.utc),
                    heartbeat_at=datetime.now(timezone.utc),
                    worker_id=None,
                )
                .execution_options(synchronize_session=False)
            )
            session.commit()
            session.expire_all()
            return updated.rowcount == 1
        except SQLAlchemyError:
            session.rollback()
            raise

    def cancel_pending(self, session: Session, job_id: str) -> bool:
        try:
            cancelled = session.execute(
                update(BackgroundJob)
                .where(
                    BackgroundJob.id == job_id,
                    BackgroundJob.status == "pending",
                )
                .values(
                    status="cancelled",
                    message="Cancelled before execution.",
                    completed_at=datetime.now(timezone.utc),
                )
                .execution_options(synchronize_session=False)
            )
            session.commit()
            session.expire_all()
            return cancelled.rowcount == 1
        except SQLAlchemyError:
            session.rollback()
            raise

    def fail_stale(
        self,
        session: Session,
        *,
        stale_before: datetime,
    ) -> int:
        try:
            result = session.execute(
                update(BackgroundJob)
                .where(
                    BackgroundJob.status == "running",
                    or_(
                        BackgroundJob.heartbeat_at.is_(None),
                        BackgroundJob.heartbeat_at < stale_before,
                    ),
                )
                .values(
                    status="failed",
                    message="Worker stopped unexpectedly.",
                    error_message=(
                        "The worker lease expired. The operation may have partially "
                        "completed; inspect its linked resource before retrying."
                    ),
                    completed_at=datetime.now(timezone.utc),
                    worker_id=None,
                )
                .execution_options(synchronize_session=False)
            )
            session.commit()
            session.expire_all()
            return result.rowcount or 0
        except SQLAlchemyError:
            session.rollback()
            raise


job_repository = JobRepository()

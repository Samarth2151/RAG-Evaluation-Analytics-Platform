import logging
import threading
from datetime import datetime, timedelta, timezone
from collections.abc import Callable

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import ApplicationError
from app.database import session as database_session
from app.repositories.jobs import JobRepository, job_repository
from app.schemas.evaluations import EvaluationRunRequest
from app.services.advanced.experiments import experiment_service
from app.services.documents.service import document_service
from app.services.evaluations.runner import evaluation_service
from app.services.rag.indexing import document_indexing_service

logger = logging.getLogger(__name__)


class BackgroundJobWorker:
    def __init__(
        self,
        *,
        repository: JobRepository | None = None,
        session_factory: Callable[[], Session] | None = None,
        poll_interval_seconds: float = 0.5,
    ) -> None:
        self.repository = repository or job_repository
        self.session_factory = session_factory
        self.poll_interval_seconds = poll_interval_seconds
        self.worker_id = threading.current_thread().name + "-job-worker"
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._fail_expired_jobs()
        self._thread = threading.Thread(
            target=self._run,
            name=self.worker_id,
            daemon=True,
        )
        self._thread.start()

    def stop(self, timeout_seconds: float = 10.0) -> None:
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=timeout_seconds)
            if not self._thread.is_alive():
                self._thread = None

    def _run(self) -> None:
        while not self._stop_event.is_set():
            try:
                with self._new_session() as session:
                    job = self.repository.claim_next(session, self.worker_id)
                    snapshot = (
                        (job.id, job.job_type, dict(job.payload))
                        if job is not None
                        else None
                    )
            except SQLAlchemyError as exc:
                logger.error(
                    "Background worker could not claim a job",
                    extra={"exception_type": type(exc).__name__},
                )
                self._stop_event.wait(self.poll_interval_seconds)
                continue
            if snapshot is None:
                self._stop_event.wait(self.poll_interval_seconds)
                continue
            job_id, job_type, payload = snapshot
            self._execute(job_id, job_type, payload)

    def _execute(
        self,
        job_id: str,
        job_type: str,
        payload: dict[str, object],
    ) -> None:
        heartbeat_stop = threading.Event()
        heartbeat_thread = threading.Thread(
            target=self._heartbeat_loop,
            args=(job_id, heartbeat_stop),
            name=f"{self.worker_id}-heartbeat",
            daemon=True,
        )
        heartbeat_thread.start()
        try:
            reference = self._dispatch(job_id, job_type, payload)
        except Exception as exc:
            error_message = (
                exc.public_message
                if isinstance(exc, ApplicationError)
                else f"Operation failed ({type(exc).__name__})."
            )
            logger.error(
                "Background job failed",
                extra={
                    "job_id": job_id,
                    "job_type": job_type,
                    "exception_type": type(exc).__name__,
                },
            )
            self._finish(
                job_id,
                status="failed",
                message="Operation failed.",
                result=None,
                error_message=error_message,
            )
        else:
            result_status = reference["resource_status"]
            failed = result_status == "failed"
            self._finish(
                job_id,
                status="failed" if failed else "completed",
                message=(
                    "Operation finished with a failed resource."
                    if failed
                    else "Operation completed."
                ),
                result=reference,
                error_message=(
                    "Inspect the linked resource for its failure details."
                    if failed
                    else None
                ),
            )
        finally:
            heartbeat_stop.set()
            heartbeat_thread.join(timeout=2.0)

    def _dispatch(
        self,
        job_id: str,
        job_type: str,
        payload: dict[str, object],
    ) -> dict[str, object]:
        if job_type == "document_processing":
            document_id = self._required_payload_id(payload, "document_id")
            self._set_progress(job_id, 10, "Processing document")
            with self._new_session() as session:
                document = document_service.process_document(
                    session,
                    document_id,
                    progress_callback=lambda progress, message: self._set_progress(
                        job_id,
                        progress,
                        message,
                    ),
                )
                status = document.status
            return self._resource_reference(
                "document",
                document_id,
                status,
                f"{settings.api_prefix}/documents/{document_id}",
            )
        if job_type == "document_indexing":
            document_id = self._required_payload_id(payload, "document_id")
            self._set_progress(job_id, 10, "Preparing document index")
            with self._new_session() as session:
                index = document_indexing_service.index_document(
                    session,
                    document_id,
                    force=False,
                    progress_callback=lambda progress, message: self._set_progress(
                        job_id,
                        progress,
                        message,
                    ),
                )
                status = index.status
            return self._resource_reference(
                "document_index",
                document_id,
                status,
                f"{settings.api_prefix}/documents/{document_id}/index",
            )
        if job_type == "evaluation":
            request = EvaluationRunRequest.model_validate(payload)
            self._set_progress(job_id, 2, "Starting evaluation")
            with self._new_session() as session:
                evaluation = evaluation_service.run(
                    session,
                    request,
                    progress_callback=lambda completed, total: self._set_progress(
                        job_id,
                        2 + int(completed / max(total, 1) * 96),
                        f"Evaluated {completed} of {total} samples",
                    ),
                )
                status = evaluation.status
            return self._resource_reference(
                "evaluation",
                evaluation.id,
                status,
                f"{settings.api_prefix}/evaluations/{evaluation.id}",
            )
        if job_type == "experiment":
            experiment_id = self._required_payload_id(payload, "experiment_id")
            self._set_progress(job_id, 2, "Starting experiment")
            with self._new_session() as session:
                experiment = experiment_service.run(
                    session,
                    experiment_id,
                    progress_callback=lambda completed, total: self._set_progress(
                        job_id,
                        2 + int(completed / max(total, 1) * 96),
                        f"Completed {completed} of {total} models",
                    ),
                )
                status = experiment.status
            return self._resource_reference(
                "experiment",
                experiment_id,
                status,
                f"{settings.api_prefix}/experiments/{experiment_id}",
            )
        raise ValueError("Unsupported background job type.")

    def _set_progress(self, job_id: str, progress: int, message: str) -> None:
        try:
            with self._new_session() as session:
                self.repository.update_progress(
                    session,
                    job_id,
                    self.worker_id,
                    progress=progress,
                    message=message,
                )
        except SQLAlchemyError as exc:
            logger.error(
                "Background job progress could not be persisted",
                extra={
                    "job_id": job_id,
                    "exception_type": type(exc).__name__,
                },
            )

    def _heartbeat_loop(self, job_id: str, stop_event: threading.Event) -> None:
        interval = max(
            5.0,
            settings.background_job_lease_seconds / 3,
        )
        while not stop_event.wait(interval):
            try:
                with self._new_session() as session:
                    alive = self.repository.heartbeat(
                        session,
                        job_id,
                        self.worker_id,
                    )
                if not alive:
                    return
            except SQLAlchemyError as exc:
                logger.error(
                    "Background job heartbeat failed",
                    extra={
                        "job_id": job_id,
                        "exception_type": type(exc).__name__,
                    },
                )

    def _finish(
        self,
        job_id: str,
        *,
        status: str,
        message: str,
        result: dict[str, object] | None,
        error_message: str | None,
    ) -> None:
        try:
            with self._new_session() as session:
                updated = self.repository.finish(
                    session,
                    job_id,
                    self.worker_id,
                    status=status,
                    message=message,
                    result=result,
                    error_message=error_message,
                )
            if not updated:
                logger.warning(
                    "Background job completion was not applied",
                    extra={"job_id": job_id},
                )
        except SQLAlchemyError as exc:
            logger.error(
                "Background job completion could not be persisted",
                extra={
                    "job_id": job_id,
                    "exception_type": type(exc).__name__,
                },
            )

    def _fail_expired_jobs(self) -> None:
        stale_before = datetime.now(timezone.utc) - timedelta(
            seconds=settings.background_job_lease_seconds
        )
        try:
            with self._new_session() as session:
                failed_count = self.repository.fail_stale(
                    session,
                    stale_before=stale_before,
                )
            if failed_count:
                logger.warning(
                    "Expired background jobs were marked failed",
                    extra={"job_count": failed_count},
                )
        except SQLAlchemyError as exc:
            logger.error(
                "Expired background jobs could not be recovered",
                extra={"exception_type": type(exc).__name__},
            )

    @staticmethod
    def _required_payload_id(payload: dict[str, object], key: str) -> str:
        value = payload.get(key)
        if not isinstance(value, str) or not value:
            raise ValueError("Background job payload is invalid.")
        return value

    def _new_session(self) -> Session:
        session_factory = self.session_factory or database_session.SessionLocal
        return session_factory()

    @staticmethod
    def _resource_reference(
        resource_type: str,
        resource_id: str,
        resource_status: str,
        resource_url: str,
    ) -> dict[str, object]:
        return {
            "resource_type": resource_type,
            "resource_id": resource_id,
            "resource_status": resource_status,
            "resource_url": resource_url,
        }


background_job_worker = BackgroundJobWorker()

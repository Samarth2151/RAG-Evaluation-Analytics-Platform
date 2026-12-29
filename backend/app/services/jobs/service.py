import hashlib
import json
from uuid import uuid4

from sqlalchemy.orm import Session

from app.models.advanced import Experiment
from app.models.document import Document, DocumentIndex
from app.models.jobs import BackgroundJob
from app.repositories.evaluation_datasets import EvaluationDatasetRepository
from app.repositories.jobs import JobRepository, job_repository
from app.schemas.evaluations import EvaluationRunRequest
from app.schemas.jobs import (
    DocumentJobRequest,
    ExperimentJobRequest,
    JobListResponse,
    JobResponse,
    JobResultReference,
    JobResultResponse,
)
from app.services.advanced.errors import ExperimentNotFoundError
from app.services.documents.errors import DocumentConflictError, DocumentNotFoundError
from app.services.evaluations.errors import (
    EmptyEvaluationDatasetError,
    EvaluationDatasetNotFoundError,
)
from app.services.jobs.errors import (
    JobConflictError,
    JobNotFoundError,
    JobResultUnavailableError,
)


class JobService:
    def __init__(
        self,
        *,
        repository: JobRepository | None = None,
        dataset_repository: EvaluationDatasetRepository | None = None,
    ) -> None:
        self.repository = repository or job_repository
        self.dataset_repository = dataset_repository or EvaluationDatasetRepository()

    def create_document_processing(
        self,
        session: Session,
        request: DocumentJobRequest,
    ) -> JobResponse:
        document_id = str(request.document_id)
        document = session.get(Document, document_id)
        if document is None:
            raise DocumentNotFoundError()
        if document.status == "processing":
            raise DocumentConflictError()
        job, _ = self._create(
            session,
            job_type="document_processing",
            payload={"document_id": document_id},
            deduplication_key=f"document-processing:{document_id}",
        )
        return self._response(job)

    def create_document_indexing(
        self,
        session: Session,
        request: DocumentJobRequest,
    ) -> JobResponse:
        document_id = str(request.document_id)
        document = session.get(Document, document_id)
        if document is None:
            raise DocumentNotFoundError()
        index = session.get(DocumentIndex, document_id)
        if index is not None and index.status == "indexing":
            raise DocumentConflictError()
        job, _ = self._create(
            session,
            job_type="document_indexing",
            payload={"document_id": document_id},
            deduplication_key=f"document-indexing:{document_id}",
        )
        return self._response(job)

    def create_evaluation(
        self,
        session: Session,
        request: EvaluationRunRequest,
    ) -> JobResponse:
        dataset_id = str(request.dataset_id)
        dataset = self.dataset_repository.get(session, dataset_id)
        if dataset is None:
            raise EvaluationDatasetNotFoundError()
        _, sample_count = self.dataset_repository.list_samples(
            session,
            dataset_id,
            offset=0,
            limit=1,
        )
        if sample_count == 0:
            raise EmptyEvaluationDatasetError()
        payload = request.model_dump(mode="json")
        digest = hashlib.sha256(
            json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        job, _ = self._create(
            session,
            job_type="evaluation",
            payload=payload,
            deduplication_key=f"evaluation:{digest}",
        )
        return self._response(job)

    def create_experiment(
        self,
        session: Session,
        request: ExperimentJobRequest,
    ) -> JobResponse:
        experiment_id = str(request.experiment_id)
        experiment = session.get(Experiment, experiment_id)
        if experiment is None:
            raise ExperimentNotFoundError()
        if experiment.status != "created":
            raise JobConflictError(
                "Only a created experiment can be queued for execution."
            )
        job, _ = self._create(
            session,
            job_type="experiment",
            payload={"experiment_id": experiment_id},
            deduplication_key=f"experiment:{experiment_id}",
        )
        return self._response(job)

    def list(
        self,
        session: Session,
        *,
        offset: int,
        limit: int,
    ) -> JobListResponse:
        jobs, total = self.repository.list(session, offset=offset, limit=limit)
        return JobListResponse(
            items=[self._response(job) for job in jobs],
            total=total,
            offset=offset,
            limit=limit,
        )

    def get(self, session: Session, job_id: str) -> JobResponse:
        job = self.repository.get(session, job_id)
        if job is None:
            raise JobNotFoundError()
        return self._response(job)

    def result(self, session: Session, job_id: str) -> JobResultResponse:
        job = self.repository.get(session, job_id)
        if job is None:
            raise JobNotFoundError()
        if job.result is None:
            raise JobResultUnavailableError(
                f"The job has no linked result (status: {job.status})."
            )
        return JobResultResponse(
            job_id=job.id,
            status=job.status,
            result=JobResultReference.model_validate(job.result),
        )

    def cancel(self, session: Session, job_id: str) -> JobResponse:
        job = self.repository.get(session, job_id)
        if job is None:
            raise JobNotFoundError()
        if job.status == "cancelled":
            return self._response(job)
        if not self.repository.cancel_pending(session, job_id):
            current = self.repository.get(session, job_id)
            if current is None:
                raise JobNotFoundError()
            if current.status == "running":
                raise JobConflictError(
                    "This operation is already running and cannot be safely interrupted."
                )
            raise JobConflictError("Only a pending job can be cancelled.")
        return self.get(session, job_id)

    def _create(
        self,
        session: Session,
        *,
        job_type: str,
        payload: dict[str, object],
        deduplication_key: str,
    ) -> tuple[BackgroundJob, bool]:
        return self.repository.create_or_get_active(
            session,
            BackgroundJob(
                id=str(uuid4()),
                job_type=job_type,
                status="pending",
                payload=payload,
                deduplication_key=deduplication_key,
                progress=0,
                message="Queued",
            ),
        )

    @staticmethod
    def _response(job: BackgroundJob) -> JobResponse:
        return JobResponse(
            id=job.id,
            job_type=job.job_type,
            status=job.status,
            progress=job.progress,
            message=job.message,
            result=(
                JobResultReference.model_validate(job.result)
                if job.result is not None
                else None
            ),
            error_message=job.error_message,
            attempt_count=job.attempt_count,
            created_at=job.created_at,
            started_at=job.started_at,
            completed_at=job.completed_at,
        )


job_service = JobService()

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.evaluations import EvaluationRunRequest
from app.schemas.jobs import (
    DocumentJobRequest,
    ExperimentJobRequest,
    JobListResponse,
    JobResponse,
    JobResultResponse,
)
from app.services.jobs.service import job_service

router = APIRouter(prefix="/jobs")


@router.post(
    "/document-processing",
    response_model=JobResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def queue_document_processing(
    request: DocumentJobRequest,
    session: Annotated[Session, Depends(get_db)],
) -> JobResponse:
    return job_service.create_document_processing(session, request)


@router.post(
    "/document-indexing",
    response_model=JobResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def queue_document_indexing(
    request: DocumentJobRequest,
    session: Annotated[Session, Depends(get_db)],
) -> JobResponse:
    return job_service.create_document_indexing(session, request)


@router.post(
    "/evaluations",
    response_model=JobResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def queue_evaluation(
    request: EvaluationRunRequest,
    session: Annotated[Session, Depends(get_db)],
) -> JobResponse:
    return job_service.create_evaluation(session, request)


@router.post(
    "/experiments",
    response_model=JobResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def queue_experiment(
    request: ExperimentJobRequest,
    session: Annotated[Session, Depends(get_db)],
) -> JobResponse:
    return job_service.create_experiment(session, request)


@router.get("", response_model=JobListResponse)
def list_jobs(
    session: Annotated[Session, Depends(get_db)],
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> JobListResponse:
    return job_service.list(session, offset=offset, limit=limit)


@router.get("/{job_id}", response_model=JobResponse)
def get_job(
    job_id: UUID,
    session: Annotated[Session, Depends(get_db)],
) -> JobResponse:
    return job_service.get(session, str(job_id))


@router.get("/{job_id}/result", response_model=JobResultResponse)
def get_job_result(
    job_id: UUID,
    session: Annotated[Session, Depends(get_db)],
) -> JobResultResponse:
    return job_service.result(session, str(job_id))


@router.post("/{job_id}/cancel", response_model=JobResponse)
def cancel_job(
    job_id: UUID,
    session: Annotated[Session, Depends(get_db)],
) -> JobResponse:
    return job_service.cancel(session, str(job_id))

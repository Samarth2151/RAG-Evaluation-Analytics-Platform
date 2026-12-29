from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.evaluation import EvaluationDatasetRecord
from app.schemas.evaluations import (
    DatasetCreateRequest,
    DatasetListResponse,
    DatasetResponse,
    DatasetUpdateRequest,
    EvaluationResultListResponse,
    EvaluationResultResponse,
    EvaluationRunListResponse,
    EvaluationRunRequest,
    EvaluationRunResponse,
    EvaluationSampleBatchCreateRequest,
    EvaluationSampleCreateRequest,
    EvaluationSampleListResponse,
    EvaluationSampleResponse,
    EvaluationSampleUpdateRequest,
    EvaluationSummaryResponse,
)
from app.services.evaluations.datasets import evaluation_dataset_service
from app.services.evaluations.runner import evaluation_service

router = APIRouter()
datasets_router = APIRouter(prefix="/datasets")
evaluations_router = APIRouter(prefix="/evaluations")


def _dataset_response(
    dataset: EvaluationDatasetRecord,
    sample_count: int,
) -> DatasetResponse:
    return DatasetResponse(
        id=dataset.id,
        name=dataset.name,
        description=dataset.description,
        sample_count=sample_count,
        created_at=dataset.created_at,
        updated_at=dataset.updated_at,
    )


@datasets_router.post(
    "",
    response_model=DatasetResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_dataset(
    request: DatasetCreateRequest,
    session: Annotated[Session, Depends(get_db)],
) -> DatasetResponse:
    dataset, sample_count = evaluation_dataset_service.create_dataset(
        session,
        request,
    )
    return _dataset_response(dataset, sample_count)


@datasets_router.get("", response_model=DatasetListResponse)
def list_datasets(
    session: Annotated[Session, Depends(get_db)],
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> DatasetListResponse:
    rows, total = evaluation_dataset_service.list_datasets(
        session,
        offset=offset,
        limit=limit,
    )
    return DatasetListResponse(
        items=[_dataset_response(dataset, count) for dataset, count in rows],
        total=total,
        offset=offset,
        limit=limit,
    )


@datasets_router.get("/{dataset_id}", response_model=DatasetResponse)
def get_dataset(
    dataset_id: UUID,
    session: Annotated[Session, Depends(get_db)],
) -> DatasetResponse:
    dataset, sample_count = evaluation_dataset_service.get_dataset(
        session,
        str(dataset_id),
    )
    return _dataset_response(dataset, sample_count)


@datasets_router.put("/{dataset_id}", response_model=DatasetResponse)
def update_dataset(
    dataset_id: UUID,
    request: DatasetUpdateRequest,
    session: Annotated[Session, Depends(get_db)],
) -> DatasetResponse:
    dataset, sample_count = evaluation_dataset_service.update_dataset(
        session,
        str(dataset_id),
        request,
    )
    return _dataset_response(dataset, sample_count)


@datasets_router.delete(
    "/{dataset_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_dataset(
    dataset_id: UUID,
    session: Annotated[Session, Depends(get_db)],
) -> Response:
    evaluation_dataset_service.delete_dataset(session, str(dataset_id))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@datasets_router.post(
    "/{dataset_id}/samples",
    response_model=EvaluationSampleListResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_samples(
    dataset_id: UUID,
    request: EvaluationSampleCreateRequest | EvaluationSampleBatchCreateRequest,
    session: Annotated[Session, Depends(get_db)],
) -> EvaluationSampleListResponse:
    samples_request = (
        request.samples
        if isinstance(request, EvaluationSampleBatchCreateRequest)
        else [request]
    )
    samples = evaluation_dataset_service.add_samples(
        session,
        str(dataset_id),
        samples_request,
    )
    return EvaluationSampleListResponse(
        items=[EvaluationSampleResponse.model_validate(sample) for sample in samples],
        total=len(samples),
        offset=0,
        limit=len(samples),
    )


@datasets_router.get(
    "/{dataset_id}/samples",
    response_model=EvaluationSampleListResponse,
)
def list_samples(
    dataset_id: UUID,
    session: Annotated[Session, Depends(get_db)],
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> EvaluationSampleListResponse:
    samples, total = evaluation_dataset_service.list_samples(
        session,
        str(dataset_id),
        offset=offset,
        limit=limit,
    )
    return EvaluationSampleListResponse(
        items=[EvaluationSampleResponse.model_validate(sample) for sample in samples],
        total=total,
        offset=offset,
        limit=limit,
    )


@datasets_router.put(
    "/{dataset_id}/samples/{sample_id}",
    response_model=EvaluationSampleResponse,
)
def update_sample(
    dataset_id: UUID,
    sample_id: UUID,
    request: EvaluationSampleUpdateRequest,
    session: Annotated[Session, Depends(get_db)],
) -> EvaluationSampleResponse:
    sample = evaluation_dataset_service.update_sample(
        session,
        str(dataset_id),
        str(sample_id),
        request,
    )
    return EvaluationSampleResponse.model_validate(sample)


@datasets_router.delete(
    "/{dataset_id}/samples/{sample_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_sample(
    dataset_id: UUID,
    sample_id: UUID,
    session: Annotated[Session, Depends(get_db)],
) -> Response:
    evaluation_dataset_service.delete_sample(
        session,
        str(dataset_id),
        str(sample_id),
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@datasets_router.post(
    "/{dataset_id}/import",
    response_model=EvaluationSampleListResponse,
    status_code=status.HTTP_201_CREATED,
)
async def import_samples(
    dataset_id: UUID,
    session: Annotated[Session, Depends(get_db)],
    file: Annotated[UploadFile, File(...)],
) -> EvaluationSampleListResponse:
    samples = await evaluation_dataset_service.import_samples(
        session,
        str(dataset_id),
        file.filename,
        file,
    )
    return EvaluationSampleListResponse(
        items=[EvaluationSampleResponse.model_validate(sample) for sample in samples],
        total=len(samples),
        offset=0,
        limit=len(samples),
    )


@evaluations_router.post(
    "/run",
    response_model=EvaluationRunResponse,
    status_code=status.HTTP_201_CREATED,
)
def run_evaluation(
    request: EvaluationRunRequest,
    session: Annotated[Session, Depends(get_db)],
) -> EvaluationRunResponse:
    evaluation_run = evaluation_service.run(session, request)
    return EvaluationRunResponse.model_validate(evaluation_run)


@evaluations_router.get("", response_model=EvaluationRunListResponse)
def list_evaluations(
    session: Annotated[Session, Depends(get_db)],
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> EvaluationRunListResponse:
    runs, total = evaluation_service.list_runs(
        session,
        offset=offset,
        limit=limit,
    )
    return EvaluationRunListResponse(
        items=[EvaluationRunResponse.model_validate(run) for run in runs],
        total=total,
        offset=offset,
        limit=limit,
    )


@evaluations_router.get(
    "/{evaluation_id}",
    response_model=EvaluationRunResponse,
)
def get_evaluation(
    evaluation_id: UUID,
    session: Annotated[Session, Depends(get_db)],
) -> EvaluationRunResponse:
    evaluation_run = evaluation_service.get_run(session, str(evaluation_id))
    return EvaluationRunResponse.model_validate(evaluation_run)


@evaluations_router.get(
    "/{evaluation_id}/results",
    response_model=EvaluationResultListResponse,
)
def list_evaluation_results(
    evaluation_id: UUID,
    session: Annotated[Session, Depends(get_db)],
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> EvaluationResultListResponse:
    results, total = evaluation_service.list_results(
        session,
        str(evaluation_id),
        offset=offset,
        limit=limit,
    )
    return EvaluationResultListResponse(
        items=[EvaluationResultResponse.model_validate(result) for result in results],
        total=total,
        offset=offset,
        limit=limit,
    )


@evaluations_router.get(
    "/{evaluation_id}/summary",
    response_model=EvaluationSummaryResponse,
)
def get_evaluation_summary(
    evaluation_id: UUID,
    session: Annotated[Session, Depends(get_db)],
) -> EvaluationSummaryResponse:
    return evaluation_service.summary(session, str(evaluation_id))


router.include_router(datasets_router, tags=["evaluation datasets"])
router.include_router(evaluations_router, tags=["evaluations"])

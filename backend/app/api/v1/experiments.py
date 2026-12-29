from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.advanced import (
    ExperimentCreateRequest,
    ExperimentListResponse,
    ExperimentResponse,
    ModelExecutionResultResponse,
)
from app.services.advanced.experiments import experiment_service

router = APIRouter(prefix="/experiments")


@router.post(
    "",
    response_model=ExperimentResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_experiment(
    request: ExperimentCreateRequest,
    session: Annotated[Session, Depends(get_db)],
) -> ExperimentResponse:
    return experiment_service.create(session, request)


@router.get("", response_model=ExperimentListResponse)
def list_experiments(
    session: Annotated[Session, Depends(get_db)],
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> ExperimentListResponse:
    return experiment_service.list(session, offset=offset, limit=limit)


@router.post("/{experiment_id}/run", response_model=ExperimentResponse)
def run_experiment(
    experiment_id: UUID,
    session: Annotated[Session, Depends(get_db)],
) -> ExperimentResponse:
    return experiment_service.run(session, str(experiment_id))


@router.post("/{experiment_id}/cancel", response_model=ExperimentResponse)
def cancel_experiment(
    experiment_id: UUID,
    session: Annotated[Session, Depends(get_db)],
) -> ExperimentResponse:
    return experiment_service.cancel(session, str(experiment_id))


@router.get(
    "/{experiment_id}/results",
    response_model=list[ModelExecutionResultResponse],
)
def get_experiment_results(
    experiment_id: UUID,
    session: Annotated[Session, Depends(get_db)],
) -> list[ModelExecutionResultResponse]:
    return experiment_service.results(session, str(experiment_id))


@router.get("/{experiment_id}", response_model=ExperimentResponse)
def get_experiment(
    experiment_id: UUID,
    session: Annotated[Session, Depends(get_db)],
) -> ExperimentResponse:
    return experiment_service.get(session, str(experiment_id))


@router.delete(
    "/{experiment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_experiment(
    experiment_id: UUID,
    session: Annotated[Session, Depends(get_db)],
) -> Response:
    experiment_service.delete(session, str(experiment_id))
    return Response(status_code=status.HTTP_204_NO_CONTENT)

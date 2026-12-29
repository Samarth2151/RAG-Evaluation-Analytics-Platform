from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.advanced import (
    ComparisonRunRequest,
    ModelComparisonListResponse,
    ModelComparisonResponse,
)
from app.services.advanced.comparisons import model_comparison_service

router = APIRouter(prefix="/comparisons")


@router.post(
    "/run",
    response_model=ModelComparisonResponse,
    status_code=status.HTTP_201_CREATED,
)
def run_comparison(
    request: ComparisonRunRequest,
    session: Annotated[Session, Depends(get_db)],
) -> ModelComparisonResponse:
    return model_comparison_service.run(session, request)


@router.get("", response_model=ModelComparisonListResponse)
def list_comparisons(
    session: Annotated[Session, Depends(get_db)],
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> ModelComparisonListResponse:
    return model_comparison_service.list(session, offset=offset, limit=limit)


@router.get("/{comparison_id}", response_model=ModelComparisonResponse)
def get_comparison(
    comparison_id: UUID,
    session: Annotated[Session, Depends(get_db)],
) -> ModelComparisonResponse:
    return model_comparison_service.get(session, str(comparison_id))

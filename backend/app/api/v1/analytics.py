from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.advanced import (
    AnalyticsOverviewResponse,
    DatasetAnalyticsResponse,
    EvaluationTrendsResponse,
    ModelAnalyticsResponse,
    PerformanceAnalyticsResponse,
)
from app.services.advanced.analytics import analytics_service

router = APIRouter(prefix="/analytics")


@router.get("/overview", response_model=AnalyticsOverviewResponse)
def analytics_overview(
    session: Annotated[Session, Depends(get_db)],
) -> AnalyticsOverviewResponse:
    return analytics_service.overview(session)


@router.get("/trends", response_model=EvaluationTrendsResponse)
def evaluation_trends(
    session: Annotated[Session, Depends(get_db)],
    start_date: date | None = None,
    end_date: date | None = None,
    limit: Annotated[int, Query(ge=1, le=1_000)] = 200,
) -> EvaluationTrendsResponse:
    return analytics_service.trends(
        session,
        start_date=start_date,
        end_date=end_date,
        limit=limit,
    )


@router.get("/models", response_model=ModelAnalyticsResponse)
def model_analytics(
    session: Annotated[Session, Depends(get_db)],
    start_date: date | None = None,
    end_date: date | None = None,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=1_000)] = 100,
) -> ModelAnalyticsResponse:
    return analytics_service.models(
        session,
        start_date=start_date,
        end_date=end_date,
        offset=offset,
        limit=limit,
    )


@router.get("/datasets", response_model=DatasetAnalyticsResponse)
def dataset_analytics(
    session: Annotated[Session, Depends(get_db)],
    start_date: date | None = None,
    end_date: date | None = None,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=1_000)] = 100,
) -> DatasetAnalyticsResponse:
    return analytics_service.datasets(
        session,
        start_date=start_date,
        end_date=end_date,
        offset=offset,
        limit=limit,
    )


@router.get("/performance", response_model=PerformanceAnalyticsResponse)
def performance_analytics(
    session: Annotated[Session, Depends(get_db)],
    start_date: date | None = None,
    end_date: date | None = None,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=1_000)] = 100,
) -> PerformanceAnalyticsResponse:
    return analytics_service.performance(
        session,
        start_date=start_date,
        end_date=end_date,
        offset=offset,
        limit=limit,
    )

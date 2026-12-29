from datetime import date

from sqlalchemy.orm import Session

from app.repositories.analytics import AnalyticsRepository, analytics_repository
from app.services.advanced.errors import InvalidAnalyticsDateRangeError
from app.schemas.advanced import (
    AnalyticsOverviewResponse,
    DatasetAnalyticsItem,
    DatasetAnalyticsResponse,
    EvaluationTrendPoint,
    EvaluationTrendsResponse,
    ModelAnalyticsItem,
    ModelAnalyticsResponse,
    PerformanceAnalyticsResponse,
    PerformanceModelItem,
)


class AnalyticsService:
    def __init__(self, repository: AnalyticsRepository | None = None) -> None:
        self.repository = repository or analytics_repository

    def overview(self, session: Session) -> AnalyticsOverviewResponse:
        return AnalyticsOverviewResponse(**self.repository.overview(session))

    def trends(
        self,
        session: Session,
        *,
        start_date: date | None,
        end_date: date | None,
        limit: int,
    ) -> EvaluationTrendsResponse:
        self._validate_dates(start_date, end_date)
        rows, total = self.repository.trends(
            session,
            start_date=start_date,
            end_date=end_date,
            limit=limit,
        )
        items = [
            EvaluationTrendPoint(
                evaluation_id=run.id,
                dataset_id=run.dataset_id,
                model_provider=run.model_provider,
                model_name=run.model_name,
                status=run.status,
                created_at=run.created_at,
                total_samples=run.total_samples,
                completed_samples=run.completed_samples,
                failed_samples=run.failed_samples,
                average_faithfulness=faithfulness,
                average_answer_relevancy=answer_relevancy,
                average_context_precision=context_precision,
                average_context_recall=context_recall,
            )
            for (
                run,
                faithfulness,
                answer_relevancy,
                context_precision,
                context_recall,
            ) in reversed(rows)
        ]
        return EvaluationTrendsResponse(
            items=items,
            total=total,
            start_date=start_date,
            end_date=end_date,
        )

    def models(
        self,
        session: Session,
        *,
        start_date: date | None,
        end_date: date | None,
        offset: int,
        limit: int,
    ) -> ModelAnalyticsResponse:
        self._validate_dates(start_date, end_date)
        rows, total = self.repository.models(
            session,
            start_date=start_date,
            end_date=end_date,
            offset=offset,
            limit=limit,
        )
        return ModelAnalyticsResponse(
            items=[
                ModelAnalyticsItem(
                    model_provider=row[0],
                    model_name=row[1],
                    evaluation_runs=row[2],
                    total_samples=row[3],
                    average_faithfulness=row[4],
                    average_answer_relevancy=row[5],
                    average_context_precision=row[6],
                    average_context_recall=row[7],
                    average_response_seconds=row[8],
                    average_input_tokens=row[9],
                    average_output_tokens=row[10],
                )
                for row in rows
            ],
            total=total,
            offset=offset,
            limit=limit,
        )

    def datasets(
        self,
        session: Session,
        *,
        start_date: date | None,
        end_date: date | None,
        offset: int,
        limit: int,
    ) -> DatasetAnalyticsResponse:
        self._validate_dates(start_date, end_date)
        rows, total = self.repository.datasets(
            session,
            start_date=start_date,
            end_date=end_date,
            offset=offset,
            limit=limit,
        )
        return DatasetAnalyticsResponse(
            items=[
                DatasetAnalyticsItem(
                    dataset_id=dataset.id,
                    dataset_name=dataset.name,
                    evaluation_runs=run_count,
                    total_samples=total_samples,
                    completed_samples=completed_samples,
                    failed_samples=failed_samples,
                    average_faithfulness=faithfulness,
                    average_answer_relevancy=answer_relevancy,
                    average_context_precision=context_precision,
                    average_context_recall=context_recall,
                )
                for (
                    dataset,
                    run_count,
                    total_samples,
                    completed_samples,
                    failed_samples,
                    faithfulness,
                    answer_relevancy,
                    context_precision,
                    context_recall,
                ) in rows
            ],
            total=total,
            offset=offset,
            limit=limit,
        )

    def performance(
        self,
        session: Session,
        *,
        start_date: date | None,
        end_date: date | None,
        offset: int,
        limit: int,
    ) -> PerformanceAnalyticsResponse:
        self._validate_dates(start_date, end_date)
        summary, rows, total = self.repository.performance(
            session,
            start_date=start_date,
            end_date=end_date,
            offset=offset,
            limit=limit,
        )
        return PerformanceAnalyticsResponse(
            request_count=summary[0],
            failure_count=summary[1],
            partial_count=summary[2],
            average_retrieval_seconds=summary[3],
            average_generation_seconds=summary[4],
            average_evaluation_seconds=summary[5],
            average_total_seconds=summary[6],
            average_input_tokens=summary[7],
            average_output_tokens=summary[8],
            models=[
                PerformanceModelItem(
                    model_provider=row[0],
                    model_name=row[1],
                    request_count=row[2],
                    failure_count=row[3],
                    partial_count=row[4],
                    average_retrieval_seconds=row[5],
                    average_generation_seconds=row[6],
                    average_evaluation_seconds=row[7],
                    average_total_seconds=row[8],
                    average_input_tokens=row[9],
                    average_output_tokens=row[10],
                )
                for row in rows
            ],
            model_total=total,
            offset=offset,
            limit=limit,
        )

    @staticmethod
    def _validate_dates(start_date: date | None, end_date: date | None) -> None:
        if (
            start_date is not None
            and end_date is not None
            and start_date > end_date
        ):
            raise InvalidAnalyticsDateRangeError()


analytics_service = AnalyticsService()

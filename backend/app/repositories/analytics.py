from datetime import date, datetime, time, timedelta

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.models.advanced import Experiment, ModelComparison, PerformanceRecord
from app.models.evaluation import (
    EvaluationDatasetRecord,
    EvaluationResult,
    EvaluationRun,
)


class AnalyticsRepository:
    @staticmethod
    def _date_filters(model: object, start_date: date | None, end_date: date | None):
        created_at = getattr(model, "created_at")
        filters = []
        if start_date is not None:
            filters.append(created_at >= datetime.combine(start_date, time.min))
        if end_date is not None:
            filters.append(
                created_at
                < datetime.combine(end_date + timedelta(days=1), time.min)
            )
        return filters

    def overview(self, session: Session) -> dict[str, int | float | None]:
        run_counts = session.execute(
            select(
                func.count(EvaluationRun.id),
                func.coalesce(
                    func.sum(case((EvaluationRun.status == "completed", 1), else_=0)),
                    0,
                ),
                func.coalesce(
                    func.sum(case((EvaluationRun.status == "partial", 1), else_=0)),
                    0,
                ),
                func.coalesce(
                    func.sum(case((EvaluationRun.status == "failed", 1), else_=0)),
                    0,
                ),
                func.coalesce(func.sum(EvaluationRun.total_samples), 0),
                func.coalesce(func.sum(EvaluationRun.completed_samples), 0),
                func.coalesce(func.sum(EvaluationRun.failed_samples), 0),
            )
        ).one()
        score_averages = session.execute(
            select(
                func.avg(EvaluationResult.faithfulness_score),
                func.avg(EvaluationResult.answer_relevancy_score),
                func.avg(EvaluationResult.context_precision_score),
                func.avg(EvaluationResult.context_recall_score),
            )
        ).one()
        return {
            "total_evaluation_runs": run_counts[0] or 0,
            "completed_evaluation_runs": run_counts[1] or 0,
            "partial_evaluation_runs": run_counts[2] or 0,
            "failed_evaluation_runs": run_counts[3] or 0,
            "total_samples": run_counts[4] or 0,
            "completed_samples": run_counts[5] or 0,
            "failed_samples": run_counts[6] or 0,
            "average_faithfulness": score_averages[0],
            "average_answer_relevancy": score_averages[1],
            "average_context_precision": score_averages[2],
            "average_context_recall": score_averages[3],
            "comparison_count": session.scalar(
                select(func.count()).select_from(ModelComparison)
            )
            or 0,
            "experiment_count": session.scalar(
                select(func.count()).select_from(Experiment)
            )
            or 0,
        }

    def trends(
        self,
        session: Session,
        *,
        start_date: date | None,
        end_date: date | None,
        limit: int,
    ) -> tuple[list[tuple[object, ...]], int]:
        filters = self._date_filters(EvaluationRun, start_date, end_date)
        query = (
            select(
                EvaluationRun,
                func.avg(EvaluationResult.faithfulness_score),
                func.avg(EvaluationResult.answer_relevancy_score),
                func.avg(EvaluationResult.context_precision_score),
                func.avg(EvaluationResult.context_recall_score),
            )
            .outerjoin(
                EvaluationResult,
                EvaluationResult.evaluation_run_id == EvaluationRun.id,
            )
            .where(*filters)
            .group_by(EvaluationRun.id)
            .order_by(EvaluationRun.created_at.desc(), EvaluationRun.id)
            .limit(limit)
        )
        rows = list(session.execute(query).all())
        total = session.scalar(
            select(func.count()).select_from(EvaluationRun).where(*filters)
        ) or 0
        return rows, total

    def models(
        self,
        session: Session,
        *,
        start_date: date | None,
        end_date: date | None,
        offset: int,
        limit: int,
    ) -> tuple[list[tuple[object, ...]], int]:
        filters = self._date_filters(EvaluationRun, start_date, end_date)
        performance_filters = self._date_filters(
            PerformanceRecord, start_date, end_date
        )
        performance = (
            select(
                PerformanceRecord.model_provider.label("provider"),
                PerformanceRecord.model_name.label("model"),
                func.avg(PerformanceRecord.generation_seconds).label("avg_response"),
                func.avg(PerformanceRecord.input_tokens).label("avg_input_tokens"),
                func.avg(PerformanceRecord.output_tokens).label("avg_output_tokens"),
            )
            .where(
                PerformanceRecord.event_type == "evaluation",
                *performance_filters,
            )
            .group_by(PerformanceRecord.model_provider, PerformanceRecord.model_name)
            .subquery()
        )
        base = (
            select(
                EvaluationRun.model_provider,
                EvaluationRun.model_name,
                func.count(func.distinct(EvaluationRun.id)).label("run_count"),
                func.count(EvaluationResult.id).label("sample_count"),
                func.avg(EvaluationResult.faithfulness_score),
                func.avg(EvaluationResult.answer_relevancy_score),
                func.avg(EvaluationResult.context_precision_score),
                func.avg(EvaluationResult.context_recall_score),
                performance.c.avg_response,
                performance.c.avg_input_tokens,
                performance.c.avg_output_tokens,
            )
            .join(
                EvaluationResult,
                EvaluationResult.evaluation_run_id == EvaluationRun.id,
            )
            .outerjoin(
                performance,
                (performance.c.provider == EvaluationRun.model_provider)
                & (performance.c.model == EvaluationRun.model_name),
            )
            .where(*filters)
            .group_by(EvaluationRun.model_provider, EvaluationRun.model_name)
        )
        rows = list(
            session.execute(
                base.order_by(func.count(func.distinct(EvaluationRun.id)).desc())
                .offset(offset)
                .limit(limit)
            ).all()
        )
        grouped_models = (
            select(EvaluationRun.model_provider, EvaluationRun.model_name)
            .join(
                EvaluationResult,
                EvaluationResult.evaluation_run_id == EvaluationRun.id,
            )
            .where(*filters)
            .group_by(EvaluationRun.model_provider, EvaluationRun.model_name)
            .subquery()
        )
        total = session.scalar(
            select(func.count()).select_from(grouped_models)
        ) or 0
        return rows, total

    def datasets(
        self,
        session: Session,
        *,
        start_date: date | None,
        end_date: date | None,
        offset: int,
        limit: int,
    ) -> tuple[list[tuple[object, ...]], int]:
        filters = self._date_filters(EvaluationRun, start_date, end_date)
        run_stats = (
            select(
                EvaluationRun.dataset_id.label("dataset_id"),
                func.count(EvaluationRun.id).label("run_count"),
                func.coalesce(func.sum(EvaluationRun.total_samples), 0).label(
                    "total_samples"
                ),
                func.coalesce(func.sum(EvaluationRun.completed_samples), 0).label(
                    "completed_samples"
                ),
                func.coalesce(func.sum(EvaluationRun.failed_samples), 0).label(
                    "failed_samples"
                ),
            )
            .where(*filters)
            .group_by(EvaluationRun.dataset_id)
            .subquery()
        )
        score_stats = (
            select(
                EvaluationRun.dataset_id.label("dataset_id"),
                func.avg(EvaluationResult.faithfulness_score).label("faithfulness"),
                func.avg(EvaluationResult.answer_relevancy_score).label(
                    "answer_relevancy"
                ),
                func.avg(EvaluationResult.context_precision_score).label(
                    "context_precision"
                ),
                func.avg(EvaluationResult.context_recall_score).label(
                    "context_recall"
                ),
            )
            .join(
                EvaluationResult,
                EvaluationResult.evaluation_run_id == EvaluationRun.id,
            )
            .where(*filters)
            .group_by(EvaluationRun.dataset_id)
            .subquery()
        )
        base = (
            select(
                EvaluationDatasetRecord,
                run_stats.c.run_count,
                run_stats.c.total_samples,
                run_stats.c.completed_samples,
                run_stats.c.failed_samples,
                score_stats.c.faithfulness,
                score_stats.c.answer_relevancy,
                score_stats.c.context_precision,
                score_stats.c.context_recall,
            )
            .join(run_stats, run_stats.c.dataset_id == EvaluationDatasetRecord.id)
            .outerjoin(
                score_stats,
                score_stats.c.dataset_id == EvaluationDatasetRecord.id,
            )
        )
        rows = list(
            session.execute(
                base.order_by(run_stats.c.run_count.desc(), EvaluationDatasetRecord.name)
                .offset(offset)
                .limit(limit)
            ).all()
        )
        total = session.scalar(
            select(func.count()).select_from(run_stats)
        ) or 0
        return rows, total

    def performance(
        self,
        session: Session,
        *,
        start_date: date | None,
        end_date: date | None,
        offset: int,
        limit: int,
    ) -> tuple[tuple[object, ...], list[tuple[object, ...]], int]:
        filters = self._date_filters(PerformanceRecord, start_date, end_date)
        summary_query = select(
            func.count(PerformanceRecord.id),
            func.coalesce(
                func.sum(case((PerformanceRecord.status == "failed", 1), else_=0)),
                0,
            ),
            func.coalesce(
                func.sum(case((PerformanceRecord.status == "partial", 1), else_=0)),
                0,
            ),
            func.avg(PerformanceRecord.retrieval_seconds),
            func.avg(PerformanceRecord.generation_seconds),
            func.avg(PerformanceRecord.evaluation_seconds),
            func.avg(PerformanceRecord.total_seconds),
            func.avg(PerformanceRecord.input_tokens),
            func.avg(PerformanceRecord.output_tokens),
        ).where(*filters)
        summary = session.execute(summary_query).one()
        grouped_query = (
            select(
                PerformanceRecord.model_provider,
                PerformanceRecord.model_name,
                func.count(PerformanceRecord.id),
                func.coalesce(
                    func.sum(
                        case((PerformanceRecord.status == "failed", 1), else_=0)
                    ),
                    0,
                ),
                func.coalesce(
                    func.sum(
                        case((PerformanceRecord.status == "partial", 1), else_=0)
                    ),
                    0,
                ),
                func.avg(PerformanceRecord.retrieval_seconds),
                func.avg(PerformanceRecord.generation_seconds),
                func.avg(PerformanceRecord.evaluation_seconds),
                func.avg(PerformanceRecord.total_seconds),
                func.avg(PerformanceRecord.input_tokens),
                func.avg(PerformanceRecord.output_tokens),
            )
            .where(*filters)
            .group_by(PerformanceRecord.model_provider, PerformanceRecord.model_name)
        )
        rows = list(
            session.execute(
                grouped_query.order_by(func.count(PerformanceRecord.id).desc())
                .offset(offset)
                .limit(limit)
            ).all()
        )
        grouped_models = (
            select(
                PerformanceRecord.model_provider,
                PerformanceRecord.model_name,
            )
            .where(*filters)
            .group_by(PerformanceRecord.model_provider, PerformanceRecord.model_name)
            .subquery()
        )
        total = session.scalar(
            select(func.count()).select_from(grouped_models)
        ) or 0
        return summary, rows, total


analytics_repository = AnalyticsRepository()

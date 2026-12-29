from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from app.models.advanced import PerformanceRecord
from app.models.evaluation import EvaluationResult, EvaluationRun


class EvaluationRepository:
    def create_run(
        self,
        session: Session,
        evaluation_run: EvaluationRun,
    ) -> EvaluationRun:
        try:
            session.add(evaluation_run)
            session.commit()
            session.refresh(evaluation_run)
            return evaluation_run
        except SQLAlchemyError:
            session.rollback()
            raise

    def get_run(self, session: Session, evaluation_id: str) -> EvaluationRun | None:
        return session.get(EvaluationRun, evaluation_id)

    def list_runs(
        self,
        session: Session,
        *,
        offset: int,
        limit: int,
    ) -> tuple[Sequence[EvaluationRun], int]:
        runs = session.scalars(
            select(EvaluationRun)
            .options(selectinload(EvaluationRun.dataset))
            .order_by(EvaluationRun.created_at.desc(), EvaluationRun.id)
            .offset(offset)
            .limit(limit)
        ).all()
        total = session.scalar(select(func.count()).select_from(EvaluationRun)) or 0
        return runs, total

    def add_result(
        self,
        session: Session,
        evaluation_id: str,
        result: EvaluationResult,
        performance: PerformanceRecord | None = None,
    ) -> EvaluationResult:
        try:
            evaluation_run = session.get(EvaluationRun, evaluation_id)
            if evaluation_run is None:
                raise LookupError("Evaluation run was not found.")
            session.add(result)
            if result.status == "failed":
                evaluation_run.failed_samples += 1
            else:
                evaluation_run.completed_samples += 1
            if performance is not None:
                session.add(performance)
            session.commit()
            session.refresh(result)
            return result
        except SQLAlchemyError:
            session.rollback()
            raise

    def finish_run(
        self,
        session: Session,
        evaluation_id: str,
        *,
        status: str,
        error_message: str | None = None,
    ) -> EvaluationRun:
        try:
            evaluation_run = session.get(EvaluationRun, evaluation_id)
            if evaluation_run is None:
                raise LookupError("Evaluation run was not found.")
            evaluation_run.status = status
            evaluation_run.completed_at = datetime.now(timezone.utc)
            evaluation_run.error_message = (
                error_message[:1000] if error_message is not None else None
            )
            session.commit()
            session.refresh(evaluation_run)
            return evaluation_run
        except SQLAlchemyError:
            session.rollback()
            raise

    def list_results(
        self,
        session: Session,
        evaluation_id: str,
        *,
        offset: int = 0,
        limit: int | None = None,
    ) -> tuple[Sequence[EvaluationResult], int]:
        query = (
            select(EvaluationResult)
            .where(EvaluationResult.evaluation_run_id == evaluation_id)
            .order_by(EvaluationResult.created_at, EvaluationResult.id)
            .offset(offset)
        )
        if limit is not None:
            query = query.limit(limit)
        results = session.scalars(query).all()
        total = session.scalar(
            select(func.count())
            .select_from(EvaluationResult)
            .where(EvaluationResult.evaluation_run_id == evaluation_id)
        ) or 0
        return results, total

    def get_results(self, session: Session, evaluation_id: str) -> list[EvaluationResult]:
        return list(
            session.scalars(
                select(EvaluationResult)
                .where(EvaluationResult.evaluation_run_id == evaluation_id)
                .order_by(EvaluationResult.created_at, EvaluationResult.id)
            ).all()
        )

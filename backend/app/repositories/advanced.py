from datetime import datetime, timezone
from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from app.models.advanced import (
    Experiment,
    ExperimentResult,
    ModelComparison,
    ModelComparisonResult,
)


class AdvancedRepository:
    def create_comparison(
        self,
        session: Session,
        comparison: ModelComparison,
    ) -> ModelComparison:
        try:
            session.add(comparison)
            session.commit()
            session.refresh(comparison)
            return comparison
        except SQLAlchemyError:
            session.rollback()
            raise

    def get_comparison(
        self,
        session: Session,
        comparison_id: str,
    ) -> ModelComparison | None:
        return session.scalar(
            select(ModelComparison)
            .options(selectinload(ModelComparison.results))
            .where(ModelComparison.id == comparison_id)
        )

    def list_comparisons(
        self,
        session: Session,
        *,
        offset: int,
        limit: int,
    ) -> tuple[list[ModelComparison], int]:
        rows = list(
            session.scalars(
                select(ModelComparison)
                .options(selectinload(ModelComparison.results))
                .order_by(ModelComparison.created_at.desc(), ModelComparison.id)
                .offset(offset)
                .limit(limit)
            ).all()
        )
        total = session.scalar(
            select(func.count()).select_from(ModelComparison)
        ) or 0
        return rows, total

    def add_comparison_result(
        self,
        session: Session,
        result: ModelComparisonResult,
    ) -> ModelComparisonResult:
        try:
            session.add(result)
            session.commit()
            session.refresh(result)
            return result
        except SQLAlchemyError:
            session.rollback()
            raise

    def finish_comparison(
        self,
        session: Session,
        comparison_id: str,
        *,
        status: str,
    ) -> ModelComparison:
        try:
            comparison = session.get(ModelComparison, comparison_id)
            if comparison is None:
                raise LookupError("Model comparison was not found.")
            comparison.status = status
            comparison.completed_at = datetime.now(timezone.utc)
            session.commit()
            session.refresh(comparison)
            return comparison
        except SQLAlchemyError:
            session.rollback()
            raise

    def create_experiment(
        self,
        session: Session,
        experiment: Experiment,
    ) -> Experiment:
        try:
            session.add(experiment)
            session.commit()
            session.refresh(experiment)
            return experiment
        except SQLAlchemyError:
            session.rollback()
            raise

    def get_experiment(
        self,
        session: Session,
        experiment_id: str,
    ) -> Experiment | None:
        return session.scalar(
            select(Experiment)
            .options(selectinload(Experiment.results))
            .where(Experiment.id == experiment_id)
            .execution_options(populate_existing=True)
        )

    def list_experiments(
        self,
        session: Session,
        *,
        offset: int,
        limit: int,
    ) -> tuple[list[Experiment], int]:
        rows = list(
            session.scalars(
                select(Experiment)
                .options(selectinload(Experiment.results))
                .order_by(Experiment.created_at.desc(), Experiment.id)
                .offset(offset)
                .limit(limit)
            ).all()
        )
        total = session.scalar(select(func.count()).select_from(Experiment)) or 0
        return rows, total

    def claim_experiment(self, session: Session, experiment_id: str) -> bool:
        try:
            result = session.execute(
                update(Experiment)
                .where(
                    Experiment.id == experiment_id,
                    Experiment.status == "created",
                )
                .values(
                    status="running",
                    started_at=datetime.now(timezone.utc),
                    error_message=None,
                )
                .execution_options(synchronize_session=False)
            )
            session.commit()
            return result.rowcount == 1
        except SQLAlchemyError:
            session.rollback()
            raise

    def cancel_experiment(self, session: Session, experiment_id: str) -> bool:
        try:
            result = session.execute(
                update(Experiment)
                .where(
                    Experiment.id == experiment_id,
                    Experiment.status == "created",
                )
                .values(
                    status="cancelled",
                    completed_at=datetime.now(timezone.utc),
                )
                .execution_options(synchronize_session=False)
            )
            session.commit()
            return result.rowcount == 1
        except SQLAlchemyError:
            session.rollback()
            raise

    def add_experiment_result(
        self,
        session: Session,
        result: ExperimentResult,
    ) -> ExperimentResult:
        try:
            session.add(result)
            session.commit()
            session.refresh(result)
            return result
        except SQLAlchemyError:
            session.rollback()
            raise

    def finish_experiment(
        self,
        session: Session,
        experiment_id: str,
        *,
        status: str,
        error_message: str | None = None,
    ) -> Experiment:
        try:
            experiment = session.get(Experiment, experiment_id)
            if experiment is None:
                raise LookupError("Experiment was not found.")
            experiment.status = status
            experiment.completed_at = datetime.now(timezone.utc)
            experiment.error_message = (
                error_message[:1000] if error_message is not None else None
            )
            session.commit()
            session.refresh(experiment)
            return experiment
        except SQLAlchemyError:
            session.rollback()
            raise

    def delete_experiment(self, session: Session, experiment_id: str) -> bool:
        try:
            result = session.execute(
                delete(Experiment)
                .where(
                    Experiment.id == experiment_id,
                    Experiment.status != "running",
                )
                .execution_options(synchronize_session=False)
            )
            session.commit()
            return result.rowcount == 1
        except SQLAlchemyError:
            session.rollback()
            raise


advanced_repository = AdvancedRepository()

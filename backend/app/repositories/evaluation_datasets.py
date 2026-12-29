from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models.evaluation import EvaluationDatasetRecord, EvaluationSample


class EvaluationDatasetRepository:
    def create(
        self,
        session: Session,
        dataset: EvaluationDatasetRecord,
    ) -> EvaluationDatasetRecord:
        try:
            session.add(dataset)
            session.commit()
            session.refresh(dataset)
            return dataset
        except SQLAlchemyError:
            session.rollback()
            raise

    def get(
        self,
        session: Session,
        dataset_id: str,
    ) -> EvaluationDatasetRecord | None:
        return session.get(EvaluationDatasetRecord, dataset_id)

    def list(
        self,
        session: Session,
        *,
        offset: int,
        limit: int,
    ) -> tuple[Sequence[tuple[EvaluationDatasetRecord, int]], int]:
        sample_counts = (
            select(
                EvaluationSample.dataset_id,
                func.count(EvaluationSample.id).label("sample_count"),
            )
            .group_by(EvaluationSample.dataset_id)
            .subquery()
        )
        rows = session.execute(
            select(
                EvaluationDatasetRecord,
                func.coalesce(sample_counts.c.sample_count, 0),
            )
            .outerjoin(
                sample_counts,
                sample_counts.c.dataset_id == EvaluationDatasetRecord.id,
            )
            .order_by(
                EvaluationDatasetRecord.created_at.desc(),
                EvaluationDatasetRecord.id,
            )
            .offset(offset)
            .limit(limit)
        ).all()
        total = session.scalar(
            select(func.count()).select_from(EvaluationDatasetRecord)
        ) or 0
        return rows, total

    def update(
        self,
        session: Session,
        dataset: EvaluationDatasetRecord,
        changes: dict[str, object],
    ) -> EvaluationDatasetRecord:
        try:
            for field, value in changes.items():
                setattr(dataset, field, value)
            session.commit()
            session.refresh(dataset)
            return dataset
        except SQLAlchemyError:
            session.rollback()
            raise

    def delete(
        self,
        session: Session,
        dataset: EvaluationDatasetRecord,
    ) -> None:
        try:
            session.delete(dataset)
            session.commit()
        except SQLAlchemyError:
            session.rollback()
            raise

    def has_runs(self, session: Session, dataset_id: str) -> bool:
        from app.models.advanced import Experiment, ModelComparison
        from app.models.evaluation import EvaluationRun

        for model in (EvaluationRun, ModelComparison, Experiment):
            if session.scalar(
                select(model.id).where(model.dataset_id == dataset_id).limit(1)
            ) is not None:
                return True
        return False

    def add_samples(
        self,
        session: Session,
        samples: list[EvaluationSample],
    ) -> list[EvaluationSample]:
        try:
            session.add_all(samples)
            session.commit()
            for sample in samples:
                session.refresh(sample)
            return samples
        except SQLAlchemyError:
            session.rollback()
            raise

    def get_sample(
        self,
        session: Session,
        dataset_id: str,
        sample_id: str,
    ) -> EvaluationSample | None:
        return session.scalar(
            select(EvaluationSample).where(
                EvaluationSample.id == sample_id,
                EvaluationSample.dataset_id == dataset_id,
            )
        )

    def list_samples(
        self,
        session: Session,
        dataset_id: str,
        *,
        offset: int,
        limit: int,
    ) -> tuple[Sequence[EvaluationSample], int]:
        samples = session.scalars(
            select(EvaluationSample)
            .where(EvaluationSample.dataset_id == dataset_id)
            .order_by(EvaluationSample.created_at, EvaluationSample.id)
            .offset(offset)
            .limit(limit)
        ).all()
        total = session.scalar(
            select(func.count())
            .select_from(EvaluationSample)
            .where(EvaluationSample.dataset_id == dataset_id)
        ) or 0
        return samples, total

    def update_sample(
        self,
        session: Session,
        sample: EvaluationSample,
        changes: dict[str, object],
    ) -> EvaluationSample:
        try:
            for field, value in changes.items():
                if field == "metadata":
                    field = "sample_metadata"
                    value = value or {}
                setattr(sample, field, value)
            session.commit()
            session.refresh(sample)
            return sample
        except SQLAlchemyError:
            session.rollback()
            raise

    def delete_sample(self, session: Session, sample: EvaluationSample) -> None:
        try:
            session.delete(sample)
            session.commit()
        except SQLAlchemyError:
            session.rollback()
            raise

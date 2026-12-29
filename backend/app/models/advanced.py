from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class ModelComparison(Base):
    __tablename__ = "model_comparisons"
    __table_args__ = (
        CheckConstraint(
            "status IN ('running', 'completed', 'partial', 'failed')",
            name="valid_status",
        ),
        Index("ix_model_comparisons_dataset_created", "dataset_id", "created_at"),
        Index("ix_model_comparisons_status_created", "status", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    dataset_id: Mapped[str] = mapped_column(
        ForeignKey("evaluation_datasets.id", ondelete="RESTRICT"),
        nullable=False,
    )
    selected_models: Mapped[list[dict[str, str]]] = mapped_column(
        JSON, nullable=False
    )
    configuration: Mapped[dict[str, object]] = mapped_column(JSON, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    results: Mapped[list["ModelComparisonResult"]] = relationship(
        back_populates="comparison",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="ModelComparisonResult.created_at, ModelComparisonResult.id",
    )


class ModelComparisonResult(Base):
    __tablename__ = "model_comparison_results"
    __table_args__ = (
        CheckConstraint(
            "status IN ('completed', 'partial', 'failed')",
            name="valid_status",
        ),
        UniqueConstraint(
            "comparison_id",
            "model_provider",
            "model_name",
            name="uq_comparison_results_model",
        ),
        Index("ix_comparison_results_comparison", "comparison_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    comparison_id: Mapped[str] = mapped_column(
        ForeignKey("model_comparisons.id", ondelete="CASCADE"),
        nullable=False,
    )
    model_provider: Mapped[str] = mapped_column(String(20), nullable=False)
    model_name: Mapped[str] = mapped_column(String(255), nullable=False)
    evaluation_run_id: Mapped[str | None] = mapped_column(
        ForeignKey("evaluation_runs.id", ondelete="SET NULL"),
        nullable=True,
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    comparison: Mapped[ModelComparison] = relationship(back_populates="results")


class Experiment(Base):
    __tablename__ = "experiments"
    __table_args__ = (
        CheckConstraint(
            "status IN ('created', 'running', 'completed', 'partial', 'failed', 'cancelled')",
            name="valid_status",
        ),
        Index("ix_experiments_dataset_created", "dataset_id", "created_at"),
        Index("ix_experiments_status_created", "status", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    dataset_id: Mapped[str] = mapped_column(
        ForeignKey("evaluation_datasets.id", ondelete="RESTRICT"),
        nullable=False,
    )
    selected_models: Mapped[list[dict[str, str]]] = mapped_column(
        JSON, nullable=False
    )
    configuration: Mapped[dict[str, object]] = mapped_column(JSON, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    results: Mapped[list["ExperimentResult"]] = relationship(
        back_populates="experiment",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="ExperimentResult.created_at, ExperimentResult.id",
    )


class ExperimentResult(Base):
    __tablename__ = "experiment_results"
    __table_args__ = (
        CheckConstraint(
            "status IN ('completed', 'partial', 'failed')",
            name="valid_status",
        ),
        UniqueConstraint(
            "experiment_id",
            "model_provider",
            "model_name",
            name="uq_experiment_results_model",
        ),
        Index("ix_experiment_results_experiment", "experiment_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    experiment_id: Mapped[str] = mapped_column(
        ForeignKey("experiments.id", ondelete="CASCADE"),
        nullable=False,
    )
    model_provider: Mapped[str] = mapped_column(String(20), nullable=False)
    model_name: Mapped[str] = mapped_column(String(255), nullable=False)
    evaluation_run_id: Mapped[str | None] = mapped_column(
        ForeignKey("evaluation_runs.id", ondelete="SET NULL"),
        nullable=True,
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    experiment: Mapped[Experiment] = relationship(back_populates="results")


class PerformanceRecord(Base):
    __tablename__ = "performance_records"
    __table_args__ = (
        CheckConstraint(
            "event_type IN ('chat', 'evaluation')",
            name="valid_event_type",
        ),
        CheckConstraint(
            "status IN ('completed', 'partial', 'failed')",
            name="valid_status",
        ),
        CheckConstraint(
            "total_seconds >= 0 AND "
            "(retrieval_seconds IS NULL OR retrieval_seconds >= 0) AND "
            "(generation_seconds IS NULL OR generation_seconds >= 0) AND "
            "(evaluation_seconds IS NULL OR evaluation_seconds >= 0)",
            name="nonnegative_durations",
        ),
        CheckConstraint(
            "(input_tokens IS NULL OR input_tokens >= 0) AND "
            "(output_tokens IS NULL OR output_tokens >= 0)",
            name="nonnegative_tokens",
        ),
        UniqueConstraint(
            "evaluation_run_id",
            "sample_id",
            "event_type",
            name="uq_performance_run_sample_event",
        ),
        Index("ix_performance_event_created", "event_type", "created_at"),
        Index(
            "ix_performance_model_created",
            "model_provider",
            "model_name",
            "created_at",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    event_type: Mapped[str] = mapped_column(String(20), nullable=False)
    evaluation_run_id: Mapped[str | None] = mapped_column(
        ForeignKey("evaluation_runs.id", ondelete="SET NULL"),
        nullable=True,
    )
    sample_id: Mapped[str | None] = mapped_column(
        ForeignKey("evaluation_samples.id", ondelete="SET NULL"),
        nullable=True,
    )
    model_provider: Mapped[str] = mapped_column(String(20), nullable=False)
    model_name: Mapped[str] = mapped_column(String(255), nullable=False)
    evaluator_provider: Mapped[str | None] = mapped_column(String(20), nullable=True)
    evaluator_model: Mapped[str | None] = mapped_column(String(255), nullable=True)
    retrieval_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    generation_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    evaluation_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    total_seconds: Mapped[float] = mapped_column(Float, nullable=False)
    input_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    output_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

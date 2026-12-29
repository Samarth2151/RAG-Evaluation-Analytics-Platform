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


class EvaluationDatasetRecord(Base):
    __tablename__ = "evaluation_datasets"
    __table_args__ = (
        CheckConstraint("length(trim(name)) > 0", name="nonempty_name"),
        Index("ix_evaluation_datasets_created_at", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    samples: Mapped[list["EvaluationSample"]] = relationship(
        back_populates="dataset",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="EvaluationSample.created_at, EvaluationSample.id",
    )
    runs: Mapped[list["EvaluationRun"]] = relationship(
        back_populates="dataset",
        passive_deletes=True,
    )


class EvaluationSample(Base):
    __tablename__ = "evaluation_samples"
    __table_args__ = (
        CheckConstraint("length(trim(question)) > 0", name="nonempty_question"),
        Index("ix_evaluation_samples_dataset_id", "dataset_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    dataset_id: Mapped[str] = mapped_column(
        ForeignKey("evaluation_datasets.id", ondelete="CASCADE"),
        nullable=False,
    )
    question: Mapped[str] = mapped_column(Text, nullable=False)
    ground_truth: Mapped[str | None] = mapped_column(Text, nullable=True)
    expected_context: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    sample_metadata: Mapped[dict[str, object]] = mapped_column(
        "metadata", JSON, nullable=False, default=dict, server_default="{}"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    dataset: Mapped[EvaluationDatasetRecord] = relationship(
        back_populates="samples"
    )
    results: Mapped[list["EvaluationResult"]] = relationship(
        back_populates="sample",
        passive_deletes=True,
    )


class EvaluationRun(Base):
    __tablename__ = "evaluation_runs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('running', 'completed', 'partial', 'failed')",
            name="valid_status",
        ),
        CheckConstraint("total_samples >= 0", name="nonnegative_total_samples"),
        CheckConstraint(
            "completed_samples >= 0 AND completed_samples <= total_samples",
            name="valid_completed_samples",
        ),
        CheckConstraint(
            "failed_samples >= 0 AND failed_samples <= total_samples",
            name="valid_failed_samples",
        ),
        Index("ix_evaluation_runs_dataset_created_at", "dataset_id", "created_at"),
        Index("ix_evaluation_runs_status_created_at", "status", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    dataset_id: Mapped[str] = mapped_column(
        ForeignKey("evaluation_datasets.id", ondelete="RESTRICT"),
        nullable=False,
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    model_provider: Mapped[str] = mapped_column(String(20), nullable=False)
    model_name: Mapped[str] = mapped_column(String(255), nullable=False)
    evaluator_provider: Mapped[str] = mapped_column(String(20), nullable=False)
    evaluator_model: Mapped[str] = mapped_column(String(255), nullable=False)
    selected_metrics: Mapped[list[str]] = mapped_column(
        JSON, nullable=False, default=list
    )
    total_samples: Mapped[int] = mapped_column(Integer, nullable=False)
    completed_samples: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    failed_samples: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    dataset: Mapped[EvaluationDatasetRecord] = relationship(back_populates="runs")
    results: Mapped[list["EvaluationResult"]] = relationship(
        back_populates="evaluation_run",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="EvaluationResult.created_at, EvaluationResult.id",
    )


class EvaluationResult(Base):
    __tablename__ = "evaluation_results"
    __table_args__ = (
        CheckConstraint(
            "status IN ('completed', 'partial', 'failed')",
            name="valid_status",
        ),
        CheckConstraint(
            "faithfulness_score IS NULL OR "
            "(faithfulness_score >= 0 AND faithfulness_score <= 1)",
            name="valid_faithfulness_score",
        ),
        CheckConstraint(
            "answer_relevancy_score IS NULL OR "
            "(answer_relevancy_score >= 0 AND answer_relevancy_score <= 1)",
            name="valid_answer_relevancy_score",
        ),
        CheckConstraint(
            "context_precision_score IS NULL OR "
            "(context_precision_score >= 0 AND context_precision_score <= 1)",
            name="valid_context_precision_score",
        ),
        CheckConstraint(
            "context_recall_score IS NULL OR "
            "(context_recall_score >= 0 AND context_recall_score <= 1)",
            name="valid_context_recall_score",
        ),
        CheckConstraint(
            "answer_correctness_score IS NULL OR "
            "(answer_correctness_score >= 0 AND answer_correctness_score <= 1)",
            name="valid_answer_correctness_score",
        ),
        CheckConstraint(
            "execution_time IS NULL OR execution_time >= 0",
            name="nonnegative_execution_time",
        ),
        UniqueConstraint(
            "evaluation_run_id",
            "sample_id",
            name="uq_evaluation_results_run_sample",
        ),
        Index("ix_evaluation_results_run_status", "evaluation_run_id", "status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    evaluation_run_id: Mapped[str] = mapped_column(
        ForeignKey("evaluation_runs.id", ondelete="CASCADE"),
        nullable=False,
    )
    sample_id: Mapped[str | None] = mapped_column(
        ForeignKey("evaluation_samples.id", ondelete="SET NULL"),
        nullable=True,
    )
    question: Mapped[str] = mapped_column(Text, nullable=False)
    generated_answer: Mapped[str | None] = mapped_column(Text, nullable=True)
    reference_answer: Mapped[str | None] = mapped_column(Text, nullable=True)
    retrieved_contexts: Mapped[list[str]] = mapped_column(
        JSON, nullable=False, default=list, server_default="[]"
    )
    faithfulness_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    answer_relevancy_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    context_precision_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    context_recall_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    answer_correctness_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    custom_metrics: Mapped[dict[str, float | None]] = mapped_column(
        JSON, nullable=False, default=dict, server_default="{}"
    )
    execution_time: Mapped[float | None] = mapped_column(Float, nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    evaluation_run: Mapped[EvaluationRun] = relationship(back_populates="results")
    sample: Mapped[EvaluationSample | None] = relationship(
        back_populates="results"
    )

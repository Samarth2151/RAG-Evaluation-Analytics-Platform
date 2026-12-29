from datetime import date, datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.evaluations import (
    EvaluationMetric,
    EvaluationProvider,
    EvaluationSummaryResponse,
)

ExperimentStatus = Literal[
    "created",
    "running",
    "completed",
    "partial",
    "failed",
    "cancelled",
]
ExecutionStatus = Literal["completed", "partial", "failed"]


class ModelSelection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider: EvaluationProvider
    model_name: Annotated[str, Field(min_length=1, max_length=255)]

    @field_validator("model_name")
    @classmethod
    def normalize_model_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("model_name must contain non-whitespace text")
        return normalized


class ExperimentConfiguration(BaseModel):
    model_config = ConfigDict(extra="forbid")

    metrics: Annotated[list[EvaluationMetric], Field(min_length=1, max_length=9)] = (
        Field(
            default_factory=lambda: [
                "faithfulness",
                "answer_relevancy",
                "context_precision",
                "context_recall",
            ]
        )
    )
    top_k: Annotated[int | None, Field(ge=1, le=100)] = None
    similarity_threshold: Annotated[float | None, Field(ge=0.0, le=1.0)] = None
    retrieval_strategy: Literal["vector", "hybrid", "bm25"] = "vector"
    rerank: bool = False
    vector_weight: Annotated[float | None, Field(ge=0.0, le=1.0)] = None
    evaluation_provider: EvaluationProvider | None = None
    evaluation_model: Annotated[str | None, Field(min_length=1, max_length=255)] = None

    @field_validator("metrics")
    @classmethod
    def validate_metrics(
        cls,
        value: list[EvaluationMetric],
    ) -> list[EvaluationMetric]:
        if len(set(value)) != len(value):
            raise ValueError("metrics must not contain duplicates")
        return value

    @field_validator("evaluation_model")
    @classmethod
    def normalize_evaluation_model(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        if not normalized:
            raise ValueError("evaluation_model must contain non-whitespace text")
        return normalized


def _validate_models(models: list[ModelSelection]) -> list[ModelSelection]:
    identifiers = [(model.provider, model.model_name.casefold()) for model in models]
    if len(set(identifiers)) != len(identifiers):
        raise ValueError("models must not contain duplicate provider/model pairs")
    return models


class ComparisonRunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dataset_id: UUID
    models: Annotated[list[ModelSelection], Field(min_length=2, max_length=10)]
    configuration: ExperimentConfiguration = Field(
        default_factory=ExperimentConfiguration
    )

    @field_validator("models")
    @classmethod
    def validate_models(cls, value: list[ModelSelection]) -> list[ModelSelection]:
        return _validate_models(value)


class ExperimentCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Annotated[str, Field(min_length=1, max_length=255)]
    description: Annotated[str | None, Field(max_length=4_000)] = None
    dataset_id: UUID
    models: Annotated[list[ModelSelection], Field(min_length=2, max_length=10)]
    configuration: ExperimentConfiguration = Field(
        default_factory=ExperimentConfiguration
    )

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("name must contain non-whitespace text")
        return normalized

    @field_validator("models")
    @classmethod
    def validate_models(cls, value: list[ModelSelection]) -> list[ModelSelection]:
        return _validate_models(value)


class ModelExecutionResultResponse(BaseModel):
    id: str
    model_provider: EvaluationProvider
    model_name: str
    evaluation_run_id: str | None
    status: ExecutionStatus
    error_message: str | None
    summary: EvaluationSummaryResponse | None
    performance: "ExecutionPerformanceResponse | None" = None


class ExecutionPerformanceResponse(BaseModel):
    sample_count: int
    average_retrieval_seconds: float | None
    average_generation_seconds: float | None
    average_evaluation_seconds: float | None
    average_total_seconds: float | None
    average_input_tokens: float | None
    average_output_tokens: float | None


class ModelComparisonResponse(BaseModel):
    id: str
    dataset_id: str
    selected_models: list[ModelSelection]
    configuration: ExperimentConfiguration
    status: ExecutionStatus
    created_at: datetime
    completed_at: datetime | None
    results: list[ModelExecutionResultResponse]


class ModelComparisonListItem(BaseModel):
    id: str
    dataset_id: str
    selected_models: list[ModelSelection]
    status: ExecutionStatus
    created_at: datetime
    completed_at: datetime | None


class ModelComparisonListResponse(BaseModel):
    items: list[ModelComparisonListItem]
    total: int
    offset: int
    limit: int


class ExperimentResponse(BaseModel):
    id: str
    name: str
    description: str | None
    dataset_id: str
    selected_models: list[ModelSelection]
    configuration: ExperimentConfiguration
    status: ExperimentStatus
    created_at: datetime
    started_at: datetime | None
    completed_at: datetime | None
    error_message: str | None
    results: list[ModelExecutionResultResponse] = Field(default_factory=list)


class ExperimentListItem(BaseModel):
    id: str
    name: str
    description: str | None
    dataset_id: str
    selected_models: list[ModelSelection]
    status: ExperimentStatus
    created_at: datetime
    started_at: datetime | None
    completed_at: datetime | None
    error_message: str | None


class ExperimentListResponse(BaseModel):
    items: list[ExperimentListItem]
    total: int
    offset: int
    limit: int


class AnalyticsOverviewResponse(BaseModel):
    total_evaluation_runs: int
    completed_evaluation_runs: int
    partial_evaluation_runs: int
    failed_evaluation_runs: int
    total_samples: int
    completed_samples: int
    failed_samples: int
    average_faithfulness: float | None
    average_answer_relevancy: float | None
    average_context_precision: float | None
    average_context_recall: float | None
    comparison_count: int
    experiment_count: int


class EvaluationTrendPoint(BaseModel):
    evaluation_id: str
    dataset_id: str
    model_provider: EvaluationProvider
    model_name: str
    status: Literal["running", "completed", "partial", "failed"]
    created_at: datetime
    total_samples: int
    completed_samples: int
    failed_samples: int
    average_faithfulness: float | None
    average_answer_relevancy: float | None
    average_context_precision: float | None
    average_context_recall: float | None


class EvaluationTrendsResponse(BaseModel):
    items: list[EvaluationTrendPoint]
    total: int
    start_date: date | None
    end_date: date | None


class ModelAnalyticsItem(BaseModel):
    model_provider: EvaluationProvider
    model_name: str
    evaluation_runs: int
    total_samples: int
    average_faithfulness: float | None
    average_answer_relevancy: float | None
    average_context_precision: float | None
    average_context_recall: float | None
    average_response_seconds: float | None
    average_input_tokens: float | None
    average_output_tokens: float | None


class ModelAnalyticsResponse(BaseModel):
    items: list[ModelAnalyticsItem]
    total: int
    offset: int
    limit: int


class DatasetAnalyticsItem(BaseModel):
    dataset_id: str
    dataset_name: str
    evaluation_runs: int
    total_samples: int
    completed_samples: int
    failed_samples: int
    average_faithfulness: float | None
    average_answer_relevancy: float | None
    average_context_precision: float | None
    average_context_recall: float | None


class DatasetAnalyticsResponse(BaseModel):
    items: list[DatasetAnalyticsItem]
    total: int
    offset: int
    limit: int


class PerformanceModelItem(BaseModel):
    model_provider: EvaluationProvider
    model_name: str
    request_count: int
    failure_count: int
    partial_count: int
    average_retrieval_seconds: float | None
    average_generation_seconds: float | None
    average_evaluation_seconds: float | None
    average_total_seconds: float | None
    average_input_tokens: float | None
    average_output_tokens: float | None


class PerformanceAnalyticsResponse(BaseModel):
    request_count: int
    failure_count: int
    partial_count: int
    average_retrieval_seconds: float | None
    average_generation_seconds: float | None
    average_evaluation_seconds: float | None
    average_total_seconds: float | None
    average_input_tokens: float | None
    average_output_tokens: float | None
    models: list[PerformanceModelItem]
    model_total: int
    offset: int
    limit: int



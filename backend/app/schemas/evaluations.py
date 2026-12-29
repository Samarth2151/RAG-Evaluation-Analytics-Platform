from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    AliasChoices,
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

EvaluationMetric = Literal[
    "faithfulness",
    "answer_relevancy",
    "context_precision",
    "context_recall",
    "answer_correctness",
    "context_relevance",
    "citation_accuracy",
    "retrieval_hit_rate",
    "retrieval_mrr",
]
EvaluationProvider = Literal["ollama", "gemini"]
EvaluationRunStatus = Literal["running", "completed", "partial", "failed"]
EvaluationResultStatus = Literal["completed", "partial", "failed"]

DEFAULT_EVALUATION_METRICS: list[EvaluationMetric] = [
    "faithfulness",
    "answer_relevancy",
    "context_precision",
    "context_recall",
]


class DatasetCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Annotated[str, Field(min_length=1, max_length=255)]
    description: Annotated[str | None, Field(max_length=4_000)] = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("name must contain non-whitespace text")
        return normalized


class DatasetUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Annotated[str | None, Field(min_length=1, max_length=255)] = None
    description: Annotated[str | None, Field(max_length=4_000)] = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str | None) -> str | None:
        if value is None:
            raise ValueError("name cannot be null")
        normalized = value.strip()
        if not normalized:
            raise ValueError("name must contain non-whitespace text")
        return normalized

    @model_validator(mode="after")
    def require_changes(self) -> "DatasetUpdateRequest":
        if not self.model_fields_set:
            raise ValueError("At least one dataset field must be provided.")
        return self


class EvaluationSampleCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    question: Annotated[str, Field(min_length=1, max_length=12_000)]
    ground_truth: Annotated[str | None, Field(max_length=50_000)] = None
    expected_context: Annotated[
        list[Annotated[str, Field(min_length=1, max_length=50_000)]] | None,
        Field(max_length=100),
    ] = None
    metadata: Annotated[
        dict[str, object],
        Field(
            validation_alias=AliasChoices("sample_metadata", "metadata"),
            serialization_alias="metadata",
        ),
    ] = Field(default_factory=dict)

    @field_validator("question")
    @classmethod
    def validate_question(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("question must contain non-whitespace text")
        return normalized

    @field_validator("ground_truth")
    @classmethod
    def normalize_ground_truth(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        return normalized or None

    @field_validator("expected_context")
    @classmethod
    def normalize_expected_context(
        cls,
        value: list[str] | None,
    ) -> list[str] | None:
        if value is None:
            return None
        normalized = [context.strip() for context in value]
        if any(not context for context in normalized):
            raise ValueError("expected_context entries must not be empty")
        return normalized


class EvaluationSampleUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    question: Annotated[str | None, Field(min_length=1, max_length=12_000)] = None
    ground_truth: Annotated[str | None, Field(max_length=50_000)] = None
    expected_context: Annotated[
        list[Annotated[str, Field(min_length=1, max_length=50_000)]] | None,
        Field(max_length=100),
    ] = None
    metadata: Annotated[
        dict[str, object] | None,
        Field(
            validation_alias=AliasChoices("sample_metadata", "metadata"),
            serialization_alias="metadata",
        ),
    ] = None

    @field_validator("question")
    @classmethod
    def validate_question(cls, value: str | None) -> str | None:
        if value is None:
            raise ValueError("question cannot be null")
        normalized = value.strip()
        if not normalized:
            raise ValueError("question must contain non-whitespace text")
        return normalized

    @field_validator("ground_truth")
    @classmethod
    def normalize_ground_truth(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        return normalized or None

    @field_validator("expected_context")
    @classmethod
    def normalize_expected_context(
        cls,
        value: list[str] | None,
    ) -> list[str] | None:
        if value is None:
            return None
        normalized = [context.strip() for context in value]
        if any(not context for context in normalized):
            raise ValueError("expected_context entries must not be empty")
        return normalized

    @model_validator(mode="after")
    def require_changes(self) -> "EvaluationSampleUpdateRequest":
        if not self.model_fields_set:
            raise ValueError("At least one sample field must be provided.")
        return self


class EvaluationSampleBatchCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    samples: Annotated[
        list[EvaluationSampleCreateRequest],
        Field(min_length=1, max_length=1_000),
    ]


class DatasetResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    description: str | None
    sample_count: int = 0
    created_at: datetime
    updated_at: datetime


class DatasetListResponse(BaseModel):
    items: list[DatasetResponse]
    total: int
    offset: int
    limit: int


class EvaluationSampleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: str
    dataset_id: str
    question: str
    ground_truth: str | None
    expected_context: list[str] | None
    metadata: Annotated[
        dict[str, object],
        Field(
            validation_alias=AliasChoices("sample_metadata", "metadata"),
            serialization_alias="metadata",
        ),
    ]
    created_at: datetime


class EvaluationSampleListResponse(BaseModel):
    items: list[EvaluationSampleResponse]
    total: int
    offset: int
    limit: int


class EvaluationRunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dataset_id: UUID
    metrics: Annotated[
        list[EvaluationMetric],
        Field(min_length=1, max_length=9),
    ] = Field(default_factory=lambda: list(DEFAULT_EVALUATION_METRICS))
    top_k: Annotated[int | None, Field(ge=1, le=100)] = None
    similarity_threshold: Annotated[float | None, Field(ge=0.0, le=1.0)] = None
    retrieval_strategy: Literal["vector", "hybrid", "bm25"] = "vector"
    rerank: bool = False
    vector_weight: Annotated[float | None, Field(ge=0.0, le=1.0)] = None
    model: Annotated[str | None, Field(min_length=1, max_length=255)] = None
    model_provider: EvaluationProvider | None = None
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

    @field_validator("model", "evaluation_model")
    @classmethod
    def normalize_model(cls, value: str | None) -> str | None:
        if value is None:
            return value
        normalized = value.strip()
        if not normalized:
            raise ValueError("model names must contain non-whitespace text")
        return normalized


class EvaluationRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    dataset_id: str
    status: EvaluationRunStatus
    model_provider: EvaluationProvider
    model_name: str
    evaluator_provider: EvaluationProvider
    evaluator_model: str
    selected_metrics: list[EvaluationMetric]
    total_samples: int
    completed_samples: int
    failed_samples: int
    started_at: datetime
    completed_at: datetime | None
    error_message: str | None
    created_at: datetime


class EvaluationRunListResponse(BaseModel):
    items: list[EvaluationRunResponse]
    total: int
    offset: int
    limit: int


class EvaluationResultResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    evaluation_run_id: str
    sample_id: str | None
    question: str
    generated_answer: str | None
    reference_answer: str | None
    retrieved_contexts: list[str]
    faithfulness_score: float | None
    answer_relevancy_score: float | None
    context_precision_score: float | None
    context_recall_score: float | None
    answer_correctness_score: float | None = None
    custom_metrics: dict[str, float | None] = Field(default_factory=dict)
    execution_time: float | None
    status: EvaluationResultStatus
    error_message: str | None
    created_at: datetime


class EvaluationResultListResponse(BaseModel):
    items: list[EvaluationResultResponse]
    total: int
    offset: int
    limit: int


class EvaluationSummaryResponse(BaseModel):
    evaluation_id: str
    status: EvaluationRunStatus
    total_samples: int
    completed_samples: int
    failed_samples: int
    average_faithfulness: float | None
    average_answer_relevancy: float | None
    average_context_precision: float | None
    average_context_recall: float | None
    average_answer_correctness: float | None = None
    average_custom_metrics: dict[str, float | None] = Field(default_factory=dict)
    average_execution_time: float | None

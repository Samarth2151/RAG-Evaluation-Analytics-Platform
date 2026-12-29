from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

JobStatus = Literal["pending", "running", "completed", "failed", "cancelled"]
JobType = Literal[
    "document_processing",
    "document_indexing",
    "evaluation",
    "experiment",
]
JobResourceType = Literal[
    "document",
    "document_index",
    "evaluation",
    "experiment",
]


class DocumentJobRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    document_id: UUID


class ExperimentJobRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    experiment_id: UUID


class JobResultReference(BaseModel):
    resource_type: JobResourceType
    resource_id: str
    resource_status: str | None = None
    resource_url: str


class JobResponse(BaseModel):
    id: str
    job_type: JobType
    status: JobStatus
    progress: int
    message: str
    result: JobResultReference | None
    error_message: str | None
    attempt_count: int
    created_at: datetime
    started_at: datetime | None
    completed_at: datetime | None


class JobListResponse(BaseModel):
    items: list[JobResponse]
    total: int
    offset: int
    limit: int


class JobResultResponse(BaseModel):
    job_id: str
    status: JobStatus
    result: JobResultReference

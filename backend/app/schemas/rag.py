from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.documents import DocumentIndexStatusType


class ConversationMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Literal["user", "assistant"]
    content: Annotated[str, Field(min_length=1, max_length=12_000)]

    @field_validator("content")
    @classmethod
    def validate_content(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("conversation content must not be blank")
        return normalized


class ChatQueryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: Annotated[str, Field(min_length=1, max_length=12_000)]
    top_k: Annotated[int | None, Field(ge=1, le=100)] = None
    similarity_threshold: Annotated[float | None, Field(ge=0.0, le=1.0)] = None
    document_ids: Annotated[list[UUID] | None, Field(min_length=1, max_length=100)] = None
    model: Annotated[str | None, Field(min_length=1, max_length=255)] = None
    retrieval_strategy: Literal["vector", "hybrid", "bm25"] = "vector"
    rerank: bool = False
    vector_weight: Annotated[float | None, Field(ge=0.0, le=1.0)] = None
    conversation_history: Annotated[list[ConversationMessage], Field(max_length=8)] = Field(
        default_factory=list
    )

    @field_validator("question")
    @classmethod
    def validate_question(cls, value: str) -> str:
        question = value.strip()
        if not question:
            raise ValueError("question must contain non-whitespace text")
        return question

    @field_validator("model")
    @classmethod
    def validate_model(cls, value: str | None) -> str | None:
        if value is not None:
            normalized = value.strip()
            if not normalized:
                raise ValueError("model must contain non-whitespace text")
            return normalized
        return value

    @field_validator("document_ids")
    @classmethod
    def validate_document_ids(cls, value: list[UUID] | None) -> list[UUID] | None:
        if value is not None and len(set(value)) != len(value):
            raise ValueError("document_ids must not contain duplicates")
        return value


class RetrievedChunkResponse(BaseModel):
    chunk_id: str
    document_id: str
    filename: str
    page_number: int | None
    content: str
    similarity: float


class ChatSourceResponse(BaseModel):
    citation: str
    chunk_id: str
    document_id: str
    filename: str
    page_number: int | None
    similarity: float


class ChatQueryResponse(BaseModel):
    answer: str
    sources: list[ChatSourceResponse]
    retrieved_chunks: list[RetrievedChunkResponse]
    model: str
    provider: Literal["ollama", "gemini"]
    response_time: float
    retrieval_seconds: float | None = None
    generation_seconds: float | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None

class DocumentIndexResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    document_id: str
    status: DocumentIndexStatusType
    embedding_model: str | None
    indexed_chunk_count: int
    error_message: str | None
    updated_at: datetime | None

from datetime import datetime
from typing import Annotated, Literal

from pydantic import AliasChoices, BaseModel, ConfigDict, Field

DocumentFileType = Literal["pdf", "docx", "txt", "md"]
DocumentStatusType = Literal["uploaded", "processing", "processed", "failed"]
DocumentIndexStatusType = Literal[
    "not_indexed", "indexing", "indexed", "failed", "deleting"
]


class DocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    filename: str
    original_filename: str
    file_type: DocumentFileType
    file_size: int
    status: DocumentStatusType
    total_pages: int | None
    total_chunks: int
    created_at: datetime
    updated_at: datetime
    error_message: str | None
    indexing_status: DocumentIndexStatusType = "not_indexed"


class DocumentListResponse(BaseModel):
    items: list[DocumentResponse]
    total: int
    offset: int
    limit: int


class DocumentChunkResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: str
    document_id: str
    chunk_index: int
    content: str
    page_number: int | None
    metadata: Annotated[
        dict[str, object],
        Field(validation_alias=AliasChoices("chunk_metadata", "metadata")),
    ]
    created_at: datetime


class DocumentChunkListResponse(BaseModel):
    items: list[DocumentChunkResponse]
    total: int
    offset: int
    limit: int

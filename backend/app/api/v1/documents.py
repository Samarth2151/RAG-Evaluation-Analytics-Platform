from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.documents import (
    DocumentChunkListResponse,
    DocumentChunkResponse,
    DocumentListResponse,
    DocumentResponse,
)
from app.schemas.rag import DocumentIndexResponse
from app.services.documents.service import document_service
from app.services.rag.indexing import document_indexing_service

router = APIRouter(prefix="/documents")


@router.post(
    "/upload",
    response_model=DocumentResponse,
    status_code=status.HTTP_201_CREATED,
)
def upload_document(
    file: Annotated[UploadFile, File(...)],
    session: Annotated[Session, Depends(get_db)],
) -> DocumentResponse:
    document = document_service.upload(session, file.file, file.filename)
    return DocumentResponse.model_validate(document)


@router.get("", response_model=DocumentListResponse)
def list_documents(
    session: Annotated[Session, Depends(get_db)],
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> DocumentListResponse:
    documents, total = document_service.list_documents(
        session,
        offset=offset,
        limit=limit,
    )
    return DocumentListResponse(
        items=[DocumentResponse.model_validate(document) for document in documents],
        total=total,
        offset=offset,
        limit=limit,
    )


@router.get("/{document_id}", response_model=DocumentResponse)
def get_document(
    document_id: UUID,
    session: Annotated[Session, Depends(get_db)],
) -> DocumentResponse:
    document = document_service.get_document(session, str(document_id))
    return DocumentResponse.model_validate(document)


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    document_id: UUID,
    session: Annotated[Session, Depends(get_db)],
) -> Response:
    document_service.delete_document(session, str(document_id))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{document_id}/process", response_model=DocumentResponse)
def process_document(
    document_id: UUID,
    session: Annotated[Session, Depends(get_db)],
) -> DocumentResponse:
    document = document_service.process_document(session, str(document_id))
    return DocumentResponse.model_validate(document)


@router.post("/{document_id}/index", response_model=DocumentIndexResponse)
def index_document(
    document_id: UUID,
    session: Annotated[Session, Depends(get_db)],
) -> DocumentIndexResponse:
    document = document_service.get_document(session, str(document_id))
    index_state = document_indexing_service.index_document(
        session,
        document.id,
        force=True,
    )
    return DocumentIndexResponse.model_validate(index_state)


@router.get("/{document_id}/index", response_model=DocumentIndexResponse)
def get_document_index(
    document_id: UUID,
    session: Annotated[Session, Depends(get_db)],
) -> DocumentIndexResponse:
    document = document_service.get_document(session, str(document_id))
    index_state = document_indexing_service.get_index_state(
        session,
        document.id,
    )
    if index_state is None:
        return DocumentIndexResponse(
            document_id=document.id,
            status="not_indexed",
            embedding_model=None,
            indexed_chunk_count=0,
            error_message=None,
            updated_at=None,
        )
    return DocumentIndexResponse.model_validate(index_state)


@router.get("/{document_id}/chunks", response_model=DocumentChunkListResponse)
def list_document_chunks(
    document_id: UUID,
    session: Annotated[Session, Depends(get_db)],
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> DocumentChunkListResponse:
    chunks, total = document_service.list_chunks(
        session,
        str(document_id),
        offset=offset,
        limit=limit,
    )
    return DocumentChunkListResponse(
        items=[
            DocumentChunkResponse.model_validate(chunk)
            for chunk in chunks
        ],
        total=total,
        offset=offset,
        limit=limit,
    )

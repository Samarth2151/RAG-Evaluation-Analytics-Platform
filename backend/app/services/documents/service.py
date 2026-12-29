import logging
from collections.abc import Callable
from typing import BinaryIO
from uuid import uuid4

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models.document import Document, DocumentChunk
from app.repositories.documents import DocumentRepository
from app.services.documents.chunking import chunk_pages
from app.services.documents.errors import (
    DocumentConflictError,
    DocumentError,
    DocumentNotFoundError,
    InvalidDocumentError,
)
from app.services.documents.extraction import get_extractor
from app.services.documents.storage import (
    DocumentStorage,
    move_to_trash,
    purge_trash,
    restore_from_trash,
    resolve_managed_file,
)
from app.services.rag.indexing import (
    DocumentIndexingService,
    document_indexing_service,
)

logger = logging.getLogger(__name__)


class DocumentService:
    def __init__(
        self,
        repository: DocumentRepository | None = None,
        indexing_service: DocumentIndexingService | None = None,
    ) -> None:
        self.repository = repository or DocumentRepository()
        self.storage = DocumentStorage(self.repository)
        self.indexing_service = indexing_service or document_indexing_service

    def upload(
        self,
        session: Session,
        source: BinaryIO,
        original_filename: str | None,
    ) -> Document:
        return self.storage.store_upload(session, source, original_filename)

    def list_documents(
        self,
        session: Session,
        *,
        offset: int,
        limit: int,
    ) -> tuple[list[Document], int]:
        documents, total = self.repository.list(
            session,
            offset=offset,
            limit=limit,
        )
        return list(documents), total

    def get_document(self, session: Session, document_id: str) -> Document:
        document = self.repository.get(session, document_id)
        if document is None:
            raise DocumentNotFoundError()
        return document

    def delete_document(self, session: Session, document_id: str) -> None:
        document = self.get_document(session, document_id)
        if document.status == "processing":
            raise DocumentConflictError()

        self.indexing_service.delete_document_vectors(session, document_id)
        trash_paths = move_to_trash(document)
        try:
            deleted = self.repository.delete(session, document_id)
        except SQLAlchemyError:
            restore_from_trash(trash_paths)
            raise

        if not deleted:
            restore_from_trash(trash_paths)
            current = self.repository.get(session, document_id)
            if current is None:
                raise DocumentNotFoundError()
            raise DocumentConflictError()

        purge_trash(trash_paths, document_id)

    def process_document(
        self,
        session: Session,
        document_id: str,
        *,
        progress_callback: Callable[[int, str], None] | None = None,
    ) -> Document:
        document = self.get_document(session, document_id)
        if document.status == "processed":
            return document
        if document.status == "processing":
            raise DocumentConflictError()

        if not self.repository.claim_processing(session, document_id):
            current = self.repository.get(session, document_id)
            if current is None:
                raise DocumentNotFoundError()
            if current.status == "processed":
                return current
            raise DocumentConflictError()

        document = self.get_document(session, document_id)
        try:
            if progress_callback is not None:
                progress_callback(5, "Extracting document text")
            path = resolve_managed_file(document.file_path)
            if not path.is_file():
                raise InvalidDocumentError("The stored document file is unavailable.")
            pages = get_extractor(document.file_type).extract(path)
            text_chunks = chunk_pages(pages)
            if not text_chunks:
                raise InvalidDocumentError("The document contains no extractable text.")
            if progress_callback is not None:
                progress_callback(45, "Document text extracted")
        except DocumentError as exc:
            return self._mark_processing_failed(
                session, document_id, exc.message, type(exc).__name__
            )
        except (OSError, ValueError, RuntimeError) as exc:
            return self._mark_processing_failed(
                session,
                document_id,
                "The document could not be processed. Retry it or inspect server logs.",
                type(exc).__name__,
            )
        except Exception as exc:
            return self._mark_processing_failed(
                session,
                document_id,
                "The document could not be processed. Retry it or inspect server logs.",
                type(exc).__name__,
            )

        chunks = [
            DocumentChunk(
                id=str(uuid4()),
                document_id=document_id,
                chunk_index=chunk.chunk_index,
                content=chunk.content,
                page_number=chunk.page_number,
                chunk_metadata={
                    "original_filename": document.original_filename,
                    "file_type": document.file_type,
                },
            )
            for chunk in text_chunks
        ]
        try:
            if progress_callback is not None:
                progress_callback(60, "Saving document chunks")
            processed = self.repository.complete_processing(
                session,
                document_id,
                chunks,
                total_pages=len(pages) if document.file_type == "pdf" else None,
            )
        except SQLAlchemyError as exc:
            return self._mark_processing_failed(
                session,
                document_id,
                "The extracted text could not be saved. Retry processing.",
                type(exc).__name__,
            )
        if processed is None:
            raise DocumentConflictError()
        if progress_callback is not None:
            progress_callback(70, "Indexing document chunks")
        self.indexing_service.index_document(
            session,
            document_id,
            progress_callback=progress_callback,
        )
        return processed

    def list_chunks(
        self,
        session: Session,
        document_id: str,
        *,
        offset: int,
        limit: int,
    ) -> tuple[list[DocumentChunk], int]:
        self.get_document(session, document_id)
        chunks, total = self.repository.list_chunks(
            session,
            document_id,
            offset=offset,
            limit=limit,
        )
        return list(chunks), total

    def _mark_processing_failed(
        self,
        session: Session,
        document_id: str,
        error_message: str,
        exception_type: str,
    ) -> Document:
        logger.error(
            "Document processing failed",
            extra={
                "document_id": document_id,
                "exception_type": exception_type,
            },
        )
        document = self.repository.mark_failed(
            session,
            document_id,
            error_message,
        )
        if document is None:
            raise DocumentNotFoundError()
        return document


document_service = DocumentService()

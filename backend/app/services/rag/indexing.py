import logging
from collections.abc import Callable, Sequence
from typing import Protocol

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.document import Document, DocumentChunk, DocumentIndex
from app.repositories.document_indexes import DocumentIndexRepository
from app.services.documents.errors import (
    DocumentConflictError,
    DocumentNotFoundError,
    InvalidDocumentError,
)
from app.services.rag.embeddings import embedding_service
from app.services.rag.errors import (
    IndexConflictError,
    VectorStoreUnavailableError,
)
from app.services.rag.vector_store import vector_store

logger = logging.getLogger(__name__)


class EmbeddingProvider(Protocol):
    model_name: str
    dimensions: int

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]: ...


class VectorStore(Protocol):
    @staticmethod
    def collection_name_for_model(model_name: str, dimensions: int) -> str: ...

    def get_existing_ids(
        self, collection_name: str, chunk_ids: list[str]
    ) -> set[str]: ...

    def get_document_ids(self, collection_name: str, document_id: str) -> list[str]: ...

    def upsert_chunks(
        self,
        *,
        collection_name: str,
        chunk_ids: list[str],
        document_ids: list[str],
        filenames: list[str],
        page_numbers: list[int | None],
        chunk_indexes: list[int],
        contents: list[str],
        embeddings: list[list[float]],
    ) -> None: ...

    def delete_ids(self, collection_name: str, chunk_ids: list[str]) -> None: ...

    def delete_document(self, collection_name: str, document_id: str) -> None: ...


class DocumentIndexingService:
    def __init__(
        self,
        repository: DocumentIndexRepository | None = None,
        embeddings: EmbeddingProvider | None = None,
        vectors: VectorStore | None = None,
    ) -> None:
        self.repository = repository or DocumentIndexRepository()
        self.embeddings = embeddings or embedding_service
        self.vectors = vectors or vector_store

    def index_document(
        self,
        session: Session,
        document_id: str,
        *,
        force: bool = False,
        progress_callback: Callable[[int, str], None] | None = None,
    ) -> DocumentIndex:
        document = session.get(Document, document_id)
        if document is None:
            raise DocumentNotFoundError()
        if document.status != "processed":
            raise DocumentConflictError()
        chunks = list(self.repository.list_chunks(session, document_id))
        if not chunks:
            raise InvalidDocumentError(
                "The processed document has no chunks to index."
            )

        collection_name = self.vectors.collection_name_for_model(
            self.embeddings.model_name,
            self.embeddings.dimensions,
        )
        record = self.repository.start_index(
            session,
            document_id,
            embedding_model=self.embeddings.model_name,
            collection_name=collection_name,
        )
        try:
            self._upsert_chunks(
                document,
                chunks,
                collection_name=collection_name,
                force=force,
                progress_callback=progress_callback,
            )
            for old_collection in record.collection_names:
                if old_collection != collection_name:
                    self.vectors.delete_document(old_collection, document_id)
            indexed = self.repository.mark_indexed(
                session,
                document_id,
                collection_name=collection_name,
                indexed_chunk_count=len(chunks),
            )
            if progress_callback is not None:
                progress_callback(95, "Document indexed")
            return indexed
        except Exception as exc:
            logger.error(
                "Document vector indexing failed",
                extra={
                    "document_id": document_id,
                    "exception_type": type(exc).__name__,
                },
            )
            return self.repository.mark_failed(
                session,
                document_id,
                "Vector indexing failed. Retry indexing after checking AI and storage services.",
            )

    def delete_document_vectors(self, session: Session, document_id: str) -> None:
        record = self.repository.get(session, document_id)
        if record is None or record.status == "not_indexed":
            return
        if record.status == "indexing":
            raise IndexConflictError()
        self.repository.mark_deleting(session, document_id)
        try:
            for collection_name in record.collection_names:
                self.vectors.delete_document(collection_name, document_id)
        except Exception as exc:
            logger.error(
                "Document vector deletion failed",
                extra={
                    "document_id": document_id,
                    "exception_type": type(exc).__name__,
                },
            )
            self.repository.mark_failed(
                session,
                document_id,
                "Vector deletion failed. Retry document deletion after checking ChromaDB.",
            )
            if isinstance(exc, VectorStoreUnavailableError):
                raise
            raise VectorStoreUnavailableError() from exc
        self.repository.mark_not_indexed(session, document_id)

    def get_index_state(
        self,
        session: Session,
        document_id: str,
    ) -> DocumentIndex | None:
        return self.repository.get(session, document_id)

    def _upsert_chunks(
        self,
        document: Document,
        chunks: list[DocumentChunk],
        *,
        collection_name: str,
        force: bool,
        progress_callback: Callable[[int, str], None] | None,
    ) -> None:
        chunk_ids = [chunk.id for chunk in chunks]
        existing_ids = (
            set()
            if force
            else self.vectors.get_existing_ids(collection_name, chunk_ids)
        )
        missing_chunks = [
            chunk for chunk in chunks if chunk.id not in existing_ids
        ]
        if progress_callback is not None:
            progress_callback(75, "Generating document embeddings")
        missing_embeddings = (
            self.embeddings.embed_documents(
                [chunk.content for chunk in missing_chunks]
            )
            if missing_chunks
            else []
        )
        if progress_callback is not None:
            progress_callback(85, "Saving document vectors")
        for start in range(0, len(missing_chunks), settings.embedding_batch_size):
            batch = missing_chunks[start : start + settings.embedding_batch_size]
            contents = [chunk.content for chunk in batch]
            batch_embeddings = missing_embeddings[
                start : start + settings.embedding_batch_size
            ]
            self.vectors.upsert_chunks(
                collection_name=collection_name,
                chunk_ids=[chunk.id for chunk in batch],
                document_ids=[document.id] * len(batch),
                filenames=[document.original_filename] * len(batch),
                page_numbers=[chunk.page_number for chunk in batch],
                chunk_indexes=[chunk.chunk_index for chunk in batch],
                contents=contents,
                embeddings=batch_embeddings,
            )
            if progress_callback is not None:
                completed = min(
                    start + len(batch),
                    len(missing_chunks),
                )
                progress_callback(
                    85
                    + int(
                        completed
                        / max(len(missing_chunks), 1)
                        * 8
                    ),
                    f"Indexed {completed} of {len(missing_chunks)} new chunks",
                )
        expected_ids = set(chunk_ids)
        stale_ids = [
            chunk_id
            for chunk_id in self.vectors.get_document_ids(
                collection_name,
                document.id,
            )
            if chunk_id not in expected_ids
        ]
        self.vectors.delete_ids(collection_name, stale_ids)


document_indexing_service = DocumentIndexingService()

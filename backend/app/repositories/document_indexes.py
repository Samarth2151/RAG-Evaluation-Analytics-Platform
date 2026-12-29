from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from app.models.document import Document, DocumentChunk, DocumentIndex
from app.services.rag.errors import IndexConflictError


class DocumentIndexRepository:
    def get(self, session: Session, document_id: str) -> DocumentIndex | None:
        return session.get(DocumentIndex, document_id)

    def list_chunks(
        self,
        session: Session,
        document_id: str,
    ) -> Sequence[DocumentChunk]:
        return session.scalars(
            select(DocumentChunk)
            .where(DocumentChunk.document_id == document_id)
            .order_by(DocumentChunk.chunk_index)
        ).all()

    def list_chunks_for_documents(
        self,
        session: Session,
        document_ids: Sequence[str],
    ) -> Sequence[DocumentChunk]:
        if not document_ids:
            return []
        return session.scalars(
            select(DocumentChunk)
            .options(selectinload(DocumentChunk.document))
            .join(Document, Document.id == DocumentChunk.document_id)
            .join(DocumentIndex, DocumentIndex.document_id == Document.id)
            .where(
                DocumentChunk.document_id.in_(document_ids),
                DocumentIndex.status == "indexed",
                Document.status == "processed",
            )
            .order_by(DocumentChunk.document_id, DocumentChunk.chunk_index)
        ).all()

    def list_indexed_document_ids(
        self,
        session: Session,
        document_ids: Sequence[str] | None = None,
    ) -> list[str]:
        query = (
            select(DocumentIndex.document_id)
            .join(Document, Document.id == DocumentIndex.document_id)
            .where(
                DocumentIndex.status == "indexed",
                Document.status == "processed",
            )
        )
        if document_ids is not None:
            if not document_ids:
                return []
            query = query.where(DocumentIndex.document_id.in_(document_ids))
        return list(session.scalars(query).all())

    def start_index(
        self,
        session: Session,
        document_id: str,
        *,
        embedding_model: str,
        collection_name: str,
    ) -> DocumentIndex:
        try:
            record = self.get(session, document_id)
            if record is not None and record.status in {"indexing", "deleting"}:
                raise IndexConflictError()
            if record is None:
                record = DocumentIndex(
                    document_id=document_id,
                    status="indexing",
                    embedding_model=embedding_model,
                    collection_names=[collection_name],
                    indexed_chunk_count=0,
                )
                session.add(record)
            else:
                record.status = "indexing"
                record.embedding_model = embedding_model
                record.collection_names = list(
                    dict.fromkeys([collection_name, *record.collection_names])
                )
                record.error_message = None
            session.commit()
            session.refresh(record)
            return record
        except IntegrityError as exc:
            session.rollback()
            if self.get(session, document_id) is not None:
                raise IndexConflictError() from exc
            raise
        except SQLAlchemyError:
            session.rollback()
            raise

    def mark_indexed(
        self,
        session: Session,
        document_id: str,
        *,
        collection_name: str,
        indexed_chunk_count: int,
    ) -> DocumentIndex:
        record = self._require_index_record(session, document_id)
        record.status = "indexed"
        record.collection_names = [collection_name]
        record.indexed_chunk_count = indexed_chunk_count
        record.error_message = None
        self._commit(session)
        return record

    def mark_failed(
        self,
        session: Session,
        document_id: str,
        error_message: str,
    ) -> DocumentIndex:
        record = self._require_index_record(session, document_id)
        record.status = "failed"
        record.error_message = error_message[:1000]
        self._commit(session)
        return record

    def mark_deleting(self, session: Session, document_id: str) -> None:
        record = self.get(session, document_id)
        if record is None:
            return
        record.status = "deleting"
        self._commit(session)

    def mark_not_indexed(self, session: Session, document_id: str) -> None:
        record = self.get(session, document_id)
        if record is None:
            return
        record.status = "not_indexed"
        record.indexed_chunk_count = 0
        record.error_message = None
        self._commit(session)

    @staticmethod
    def _require_index_record(session: Session, document_id: str) -> DocumentIndex:
        record = session.get(DocumentIndex, document_id)
        if record is None:
            raise IndexConflictError()
        return record

    @staticmethod
    def _commit(session: Session) -> None:
        try:
            session.commit()
        except SQLAlchemyError:
            session.rollback()
            raise

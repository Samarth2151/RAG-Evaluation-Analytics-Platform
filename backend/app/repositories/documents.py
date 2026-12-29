from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from app.models.document import Document, DocumentChunk


class DocumentRepository:
    def get(self, session: Session, document_id: str) -> Document | None:
        return session.get(Document, document_id)

    def get_by_hash(self, session: Session, content_sha256: str) -> Document | None:
        return session.scalar(
            select(Document).where(Document.content_sha256 == content_sha256)
        )

    def create(self, session: Session, document: Document) -> Document:
        try:
            session.add(document)
            session.commit()
            session.refresh(document)
            return document
        except SQLAlchemyError:
            session.rollback()
            raise

    def list(
        self,
        session: Session,
        *,
        offset: int,
        limit: int,
    ) -> tuple[Sequence[Document], int]:
        documents = session.scalars(
            select(Document)
            .options(selectinload(Document.index_state))
            .order_by(Document.created_at.desc(), Document.id)
            .offset(offset)
            .limit(limit)
        ).all()
        total = session.scalar(select(func.count()).select_from(Document)) or 0
        return documents, total

    def list_chunks(
        self,
        session: Session,
        document_id: str,
        *,
        offset: int,
        limit: int,
    ) -> tuple[Sequence[DocumentChunk], int]:
        chunks = session.scalars(
            select(DocumentChunk)
            .where(DocumentChunk.document_id == document_id)
            .order_by(DocumentChunk.chunk_index)
            .offset(offset)
            .limit(limit)
        ).all()
        total = session.scalar(
            select(func.count())
            .select_from(DocumentChunk)
            .where(DocumentChunk.document_id == document_id)
        ) or 0
        return chunks, total

    def claim_processing(self, session: Session, document_id: str) -> bool:
        try:
            result = session.execute(
                update(Document)
                .where(
                    Document.id == document_id,
                    Document.status.in_(("uploaded", "failed")),
                )
                .values(status="processing", error_message=None, updated_at=func.now())
            )
            session.commit()
            return result.rowcount == 1
        except SQLAlchemyError:
            session.rollback()
            raise

    def mark_failed(
        self,
        session: Session,
        document_id: str,
        error_message: str,
    ) -> Document | None:
        try:
            session.execute(
                update(Document)
                .where(Document.id == document_id, Document.status == "processing")
                .values(
                    status="failed",
                    error_message=error_message[:1000],
                    updated_at=func.now(),
                )
            )
            session.commit()
            session.expire_all()
            return self.get(session, document_id)
        except SQLAlchemyError:
            session.rollback()
            raise

    def complete_processing(
        self,
        session: Session,
        document_id: str,
        chunks: list[DocumentChunk],
        *,
        total_pages: int | None,
    ) -> Document | None:
        try:
            document = self.get(session, document_id)
            if document is None or document.status != "processing":
                session.rollback()
                return None

            session.execute(
                delete(DocumentChunk).where(
                    DocumentChunk.document_id == document_id
                )
            )
            session.add_all(chunks)
            document.status = "processed"
            document.error_message = None
            document.total_pages = total_pages
            document.total_chunks = len(chunks)
            session.commit()
            session.refresh(document)
            return document
        except SQLAlchemyError:
            session.rollback()
            raise

    def delete(self, session: Session, document_id: str) -> bool:
        try:
            result = session.execute(
                delete(Document).where(
                    Document.id == document_id,
                    Document.status != "processing",
                )
            )
            session.commit()
            return result.rowcount == 1
        except SQLAlchemyError:
            session.rollback()
            raise

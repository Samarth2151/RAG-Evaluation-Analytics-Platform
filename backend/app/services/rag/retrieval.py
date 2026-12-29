import hashlib
from dataclasses import dataclass
from collections.abc import Sequence

from sqlalchemy.orm import Session

from app.core.config import settings
from app.repositories.document_indexes import DocumentIndexRepository
from app.services.rag.embeddings import EmbeddingService, embedding_service
from app.services.rag.vector_store import ChromaVectorStore, VectorMatch, vector_store


@dataclass(frozen=True)
class RetrievedChunk:
    chunk_id: str
    document_id: str
    filename: str
    page_number: int | None
    content: str
    similarity: float


class RetrievalService:
    def __init__(
        self,
        repository: DocumentIndexRepository | None = None,
        embeddings: EmbeddingService | None = None,
        vectors: ChromaVectorStore | None = None,
    ) -> None:
        self.repository = repository or DocumentIndexRepository()
        self.embeddings = embeddings or embedding_service
        self.vectors = vectors or vector_store

    def retrieve(
        self,
        session: Session,
        question: str,
        *,
        top_k: int | None = None,
        similarity_threshold: float | None = None,
        document_ids: Sequence[str] | None = None,
    ) -> list[RetrievedChunk]:
        limit = top_k if top_k is not None else settings.retrieval_top_k
        threshold = (
            similarity_threshold
            if similarity_threshold is not None
            else settings.similarity_threshold
        )
        indexed_document_ids = self.repository.list_indexed_document_ids(
            session,
            document_ids,
        )
        if not indexed_document_ids:
            return []

        query_embedding = self.embeddings.embed_query(question)
        collection_name = self.vectors.collection_name_for_model(
            self.embeddings.model_name,
            self.embeddings.dimensions,
        )
        matches = self.vectors.query(
            collection_name=collection_name,
            embedding=query_embedding,
            top_k=limit,
            document_ids=indexed_document_ids,
        )
        return self._filter_matches(matches, limit, threshold)

    @staticmethod
    def _filter_matches(
        matches: list[VectorMatch],
        top_k: int,
        threshold: float,
    ) -> list[RetrievedChunk]:
        retrieved: list[RetrievedChunk] = []
        seen_ids: set[str] = set()
        seen_content: set[str] = set()
        for match in matches:
            similarity = min(1.0, max(0.0, 1.0 - match.distance))
            if similarity < threshold or match.chunk_id in seen_ids:
                continue
            normalized_content = " ".join(match.content.split())
            content_key = hashlib.sha256(
                normalized_content.encode("utf-8")
            ).hexdigest()
            if content_key in seen_content:
                continue
            seen_ids.add(match.chunk_id)
            seen_content.add(content_key)
            retrieved.append(
                RetrievedChunk(
                    chunk_id=match.chunk_id,
                    document_id=match.document_id,
                    filename=match.filename,
                    page_number=match.page_number,
                    content=match.content,
                    similarity=similarity,
                )
            )
            if len(retrieved) >= top_k:
                break
        return retrieved


retrieval_service = RetrievalService()

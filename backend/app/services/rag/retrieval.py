import hashlib
import math
import re
from dataclasses import dataclass
from collections.abc import Sequence
from typing import Literal

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.document import DocumentChunk
from app.repositories.document_indexes import DocumentIndexRepository
from app.services.rag.embeddings import EmbeddingService, embedding_service
from app.services.rag.vector_store import ChromaVectorStore, VectorMatch, vector_store

RetrievalStrategy = Literal["vector", "hybrid", "bm25"]
TOKEN_PATTERN = re.compile(r"[a-z0-9]+", re.IGNORECASE)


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
        strategy: RetrievalStrategy = "vector",
        rerank: bool = False,
        vector_weight: float = 0.5,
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

        vector_matches: list[VectorMatch] = []
        if strategy in {"vector", "hybrid"}:
            query_embedding = self.embeddings.embed_query(question)
            collection_name = self.vectors.collection_name_for_model(
                self.embeddings.model_name,
                self.embeddings.dimensions,
            )
            vector_matches = self.vectors.query(
                collection_name=collection_name,
                embedding=query_embedding,
                top_k=limit,
                document_ids=indexed_document_ids,
            )
        if strategy == "vector" and not rerank:
            return self._filter_matches(vector_matches, limit, threshold)

        chunks = self.repository.list_chunks_for_documents(
            session,
            indexed_document_ids,
        )
        keyword_scores = self._bm25_scores(question, chunks)
        if strategy == "bm25":
            candidates = [
                RetrievedChunk(
                    chunk_id=chunk.id,
                    document_id=chunk.document_id,
                    filename=chunk.document.filename,
                    page_number=chunk.page_number,
                    content=chunk.content,
                    similarity=keyword_scores.get(chunk.id, 0.0),
                )
                for chunk in chunks
                if keyword_scores.get(chunk.id, 0.0) > 0
            ]
            if rerank:
                candidates = self._rerank(candidates, keyword_scores)
            return self._rank_and_limit(candidates, limit, threshold)

        vector_chunks = self._filter_matches(
            vector_matches,
            max(limit * 4, limit),
            0.0,
        )
        if strategy == "hybrid":
            vector_max = max((chunk.similarity for chunk in vector_chunks), default=0.0)
            keyword_max = max(keyword_scores.values(), default=0.0)
            by_id: dict[str, RetrievedChunk] = {
                chunk.chunk_id: chunk for chunk in vector_chunks
            }
            for chunk in chunks:
                keyword_score = keyword_scores.get(chunk.id, 0.0)
                if keyword_score > 0 and chunk.id not in by_id:
                    by_id[chunk.id] = RetrievedChunk(
                        chunk_id=chunk.id,
                        document_id=chunk.document_id,
                        filename=chunk.document.filename,
                        page_number=chunk.page_number,
                        content=chunk.content,
                        similarity=0.0,
                    )
            candidates = []
            for chunk in by_id.values():
                semantic = chunk.similarity / vector_max if vector_max else 0.0
                keyword = (
                    keyword_scores.get(chunk.chunk_id, 0.0) / keyword_max
                    if keyword_max
                    else 0.0
                )
                score = vector_weight * semantic + (1.0 - vector_weight) * keyword
                candidates.append(
                    RetrievedChunk(
                        chunk_id=chunk.chunk_id,
                        document_id=chunk.document_id,
                        filename=chunk.filename,
                        page_number=chunk.page_number,
                        content=chunk.content,
                        similarity=score,
                    )
                )
            if rerank:
                candidates = self._rerank(candidates, keyword_scores)
            return self._rank_and_limit(candidates, limit, threshold)

        if rerank:
            vector_chunks = self._rerank(vector_chunks, keyword_scores)
        return self._rank_and_limit(vector_chunks, limit, threshold)

    @staticmethod
    def _rerank(
        candidates: list[RetrievedChunk],
        keyword_scores: dict[str, float],
    ) -> list[RetrievedChunk]:
        keyword_max = max(keyword_scores.values(), default=0.0)
        return [
            RetrievedChunk(
                chunk_id=chunk.chunk_id,
                document_id=chunk.document_id,
                filename=chunk.filename,
                page_number=chunk.page_number,
                content=chunk.content,
                similarity=(
                    0.7 * chunk.similarity
                    + 0.3
                    * (
                        keyword_scores.get(chunk.chunk_id, 0.0) / keyword_max
                        if keyword_max
                        else 0.0
                    )
                ),
            )
            for chunk in candidates
        ]

    @staticmethod
    def _tokens(text: str) -> list[str]:
        return [token.casefold() for token in TOKEN_PATTERN.findall(text)]

    @classmethod
    def _bm25_scores(
        cls,
        query: str,
        chunks: Sequence[DocumentChunk],
    ) -> dict[str, float]:
        query_terms = set(cls._tokens(query))
        if not query_terms or not chunks:
            return {}
        tokenized = [cls._tokens(chunk.content) for chunk in chunks]
        average_length = sum(map(len, tokenized)) / len(tokenized) or 1.0
        document_frequency = {
            term: sum(term in set(tokens) for tokens in tokenized)
            for term in query_terms
        }
        scores: dict[str, float] = {}
        for chunk, tokens in zip(chunks, tokenized, strict=True):
            term_counts = {term: tokens.count(term) for term in query_terms}
            score = 0.0
            for term, frequency in term_counts.items():
                if not frequency:
                    continue
                df = document_frequency[term]
                inverse_frequency = math.log(
                    1 + (len(chunks) - df + 0.5) / (df + 0.5)
                )
                denominator = frequency + 1.5 * (
                    1 - 0.75 + 0.75 * len(tokens) / average_length
                )
                score += inverse_frequency * frequency * 2.5 / denominator
            if score:
                scores[chunk.id] = score
        maximum = max(scores.values(), default=0.0)
        if not maximum:
            return {}
        return {chunk_id: score / maximum for chunk_id, score in scores.items()}

    @staticmethod
    def _rank_and_limit(
        candidates: list[RetrievedChunk],
        top_k: int,
        threshold: float,
    ) -> list[RetrievedChunk]:
        unique: dict[str, RetrievedChunk] = {}
        for chunk in candidates:
            if chunk.similarity >= threshold:
                unique.setdefault(chunk.chunk_id, chunk)
        return sorted(
            unique.values(),
            key=lambda chunk: chunk.similarity,
            reverse=True,
        )[:top_k]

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

import logging
import math
from collections.abc import Sequence

from langchain_core.embeddings import Embeddings
from langchain_ollama import OllamaEmbeddings

from app.core.config import settings
from app.services.rag.errors import (
    InvalidEmbeddingError,
    ModelUnavailableError,
    ProviderUnavailableError,
    model_is_missing,
)

logger = logging.getLogger(__name__)


class EmbeddingService:
    def __init__(
        self,
        embeddings: Embeddings | None = None,
        *,
        model_name: str | None = None,
        batch_size: int | None = None,
        dimensions: int | None = None,
    ) -> None:
        self.model_name = model_name or settings.embedding_model
        self.batch_size = (
            batch_size if batch_size is not None else settings.embedding_batch_size
        )
        self.dimensions = (
            dimensions if dimensions is not None else settings.embedding_dimensions
        )
        if self.batch_size < 1 or self.dimensions < 1:
            raise ValueError("Embedding batch size and dimensions must be positive.")
        self._embeddings = embeddings

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        if not texts:
            return []
        unique_texts = list(dict.fromkeys(texts))
        vectors: list[list[float]] = []
        for start in range(0, len(unique_texts), self.batch_size):
            batch = unique_texts[start : start + self.batch_size]
            try:
                result = self._provider().embed_documents(list(batch))
            except Exception as exc:
                self._raise_provider_error(exc, "Document embedding failed")
            if len(result) != len(batch):
                raise InvalidEmbeddingError()
            vectors.extend(self._validate_vector(vector) for vector in result)
        vector_by_text = dict(zip(unique_texts, vectors, strict=True))
        return [vector_by_text[text] for text in texts]

    def embed_query(self, text: str) -> list[float]:
        try:
            vector = self._provider().embed_query(text)
        except Exception as exc:
            self._raise_provider_error(exc, "Query embedding failed")
        return self._validate_vector(vector)

    def validate_connection(self) -> bool:
        self.embed_query("RAG embedding connection check")
        return True

    def _provider(self) -> Embeddings:
        if self._embeddings is None:
            self._embeddings = OllamaEmbeddings(
                model=self.model_name,
                base_url=settings.ollama_base_url,
                client_kwargs={"timeout": settings.ai_timeout_seconds},
            )
        return self._embeddings

    def _validate_vector(self, vector: Sequence[float]) -> list[float]:
        try:
            normalized = [float(value) for value in vector]
        except (TypeError, ValueError, OverflowError) as exc:
            raise InvalidEmbeddingError() from exc
        if len(normalized) != self.dimensions:
            raise InvalidEmbeddingError()
        if any(not math.isfinite(value) for value in normalized):
            raise InvalidEmbeddingError()
        return normalized

    def _raise_provider_error(self, exc: Exception, message: str) -> None:
        if model_is_missing(exc):
            logger.error(
                message,
                extra={"exception_type": type(exc).__name__, "model_unavailable": True},
            )
            raise ModelUnavailableError() from exc
        logger.error(message, extra={"exception_type": type(exc).__name__})
        raise ProviderUnavailableError() from exc


embedding_service = EmbeddingService()

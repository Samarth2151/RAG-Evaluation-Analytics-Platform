from collections.abc import Sequence
from dataclasses import dataclass
from time import perf_counter
from typing import Literal

from sqlalchemy.orm import Session

from app.core.config import settings
from app.services.rag.llm import LLMService, NO_CONTEXT_ANSWER, llm_service
from app.schemas.rag import ConversationMessage
from app.services.rag.retrieval import (
    RetrievedChunk,
    RetrievalService,
    retrieval_service,
)


@dataclass(frozen=True)
class RAGResult:
    answer: str
    retrieved_chunks: list[RetrievedChunk]
    model: str
    provider: Literal["ollama", "gemini"]
    response_time: float
    retrieval_seconds: float = 0.0
    generation_seconds: float | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None


class RAGPipeline:
    def __init__(
        self,
        retriever: RetrievalService | None = None,
        llm: LLMService | None = None,
    ) -> None:
        self.retriever = retriever or retrieval_service
        self.llm = llm or llm_service

    def query(
        self,
        session: Session,
        question: str,
        *,
        top_k: int | None = None,
        similarity_threshold: float | None = None,
        document_ids: Sequence[str] | None = None,
        model: str | None = None,
        provider: Literal["ollama", "gemini"] | None = None,
        retrieval_strategy: Literal["vector", "hybrid", "bm25"] = "vector",
        rerank: bool = False,
        vector_weight: float | None = None,
        conversation_history: Sequence[ConversationMessage] = (),
    ) -> RAGResult:
        started_at = perf_counter()
        retrieval_started = perf_counter()
        history_query = [
            message.content
            for message in conversation_history
            if message.role == "user"
        ][-3:]
        retrieval_question = " ".join(
            history_query + [question]
        )
        retrieved = self.retriever.retrieve(
            session,
            retrieval_question,
            top_k=top_k if top_k is not None else settings.retrieval_top_k,
            similarity_threshold=(
                similarity_threshold
                if similarity_threshold is not None
                else settings.similarity_threshold
            ),
            document_ids=document_ids,
            strategy=retrieval_strategy,
            rerank=rerank,
            vector_weight=(
                vector_weight
                if vector_weight is not None
                else settings.retrieval_vector_weight
            ),
        )
        retrieval_seconds = perf_counter() - retrieval_started
        generation_seconds: float | None = None
        input_tokens: int | None = None
        output_tokens: int | None = None
        if retrieved:
            generation_started = perf_counter()
            if conversation_history:
                generation = self.llm.generate_with_usage(
                    question,
                    retrieved,
                    model=model,
                    provider=provider,
                    conversation_history=conversation_history,
                )
            else:
                generation = self.llm.generate_with_usage(
                    question,
                    retrieved,
                    model=model,
                    provider=provider,
                )
            answer = generation.answer
            generation_seconds = perf_counter() - generation_started
            input_tokens = generation.input_tokens
            output_tokens = generation.output_tokens
        else:
            answer = NO_CONTEXT_ANSWER
        return RAGResult(
            answer=answer,
            retrieved_chunks=retrieved,
            model=self.llm.selected_model(model),
            provider=self.llm.selected_provider(provider),
            response_time=perf_counter() - started_at,
            retrieval_seconds=retrieval_seconds,
            generation_seconds=generation_seconds,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
        )


rag_pipeline = RAGPipeline()

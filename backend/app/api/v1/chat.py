import logging
from typing import Annotated
from time import perf_counter
from uuid import uuid4

from fastapi import APIRouter, Depends
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.errors import ApplicationError
from app.database.session import get_db
from app.models.advanced import PerformanceRecord
from app.repositories.performance import performance_repository
from app.schemas.rag import (
    ChatQueryRequest,
    ChatQueryResponse,
    ChatSourceResponse,
    RetrievedChunkResponse,
)
from app.services.rag.pipeline import rag_pipeline

router = APIRouter(prefix="/chat")
logger = logging.getLogger(__name__)


@router.post("/query", response_model=ChatQueryResponse)
def query_documents(
    request: ChatQueryRequest,
    session: Annotated[Session, Depends(get_db)],
) -> ChatQueryResponse:
    started = perf_counter()
    try:
        result = rag_pipeline.query(
            session,
            request.question,
            top_k=request.top_k,
            similarity_threshold=request.similarity_threshold,
            document_ids=(
                [str(document_id) for document_id in request.document_ids]
                if request.document_ids is not None
                else None
            ),
            model=request.model,
            retrieval_strategy=request.retrieval_strategy,
            rerank=request.rerank,
            vector_weight=request.vector_weight,
            conversation_history=request.conversation_history,
        )
    except ApplicationError as exc:
        try:
            performance_repository.add(
                session,
                PerformanceRecord(
                    id=str(uuid4()),
                    event_type="chat",
                    model_provider=rag_pipeline.llm.provider,
                    model_name=rag_pipeline.llm.selected_model(request.model),
                    retrieval_seconds=None,
                    generation_seconds=None,
                    evaluation_seconds=None,
                    total_seconds=max(0.0, perf_counter() - started),
                    input_tokens=None,
                    output_tokens=None,
                    status="failed",
                ),
            )
        except SQLAlchemyError as persistence_error:
            logger.error(
                "Failed to persist chat failure performance",
                extra={"exception_type": type(persistence_error).__name__},
            )
            raise exc from persistence_error
        raise
    performance_repository.add(
        session,
        PerformanceRecord(
            id=str(uuid4()),
            event_type="chat",
            model_provider=result.provider,
            model_name=result.model,
            retrieval_seconds=result.retrieval_seconds,
            generation_seconds=result.generation_seconds,
            evaluation_seconds=None,
            total_seconds=result.response_time,
            input_tokens=result.input_tokens,
            output_tokens=result.output_tokens,
            status="completed",
        ),
    )
    retrieved_chunks = [
        RetrievedChunkResponse(
            chunk_id=chunk.chunk_id,
            document_id=chunk.document_id,
            filename=chunk.filename,
            page_number=chunk.page_number,
            content=chunk.content,
            similarity=chunk.similarity,
        )
        for chunk in result.retrieved_chunks
    ]
    sources = [
        ChatSourceResponse(
            citation=f"[{index}]",
            chunk_id=chunk.chunk_id,
            document_id=chunk.document_id,
            filename=chunk.filename,
            page_number=chunk.page_number,
            similarity=chunk.similarity,
        )
        for index, chunk in enumerate(result.retrieved_chunks, start=1)
    ]
    return ChatQueryResponse(
        answer=result.answer,
        sources=sources,
        retrieved_chunks=retrieved_chunks,
        model=result.model,
        provider=result.provider,
        response_time=result.response_time,
        retrieval_seconds=result.retrieval_seconds,
        generation_seconds=result.generation_seconds,
        input_tokens=result.input_tokens,
        output_tokens=result.output_tokens,
    )

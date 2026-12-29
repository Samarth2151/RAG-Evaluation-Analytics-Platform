from __future__ import annotations

import asyncio
import math
from typing import TYPE_CHECKING, Protocol

from app.core.config import settings
from app.schemas.evaluations import EvaluationMetric, EvaluationProvider
from app.services.rag.embeddings import EmbeddingService, embedding_service
from app.services.evaluations.errors import EvaluationUnavailableError

if TYPE_CHECKING:
    from ragas.embeddings.base import BaseRagasEmbedding


class EvaluationSampleData(Protocol):
    user_input: str | None
    response: str | None
    retrieved_contexts: list[str] | None
    reference: str | None


def create_evaluation_embeddings(
    service: EmbeddingService,
) -> BaseRagasEmbedding:
    from ragas.embeddings.base import BaseRagasEmbedding

    class ServiceBackedEmbeddings(BaseRagasEmbedding):
        def __init__(self) -> None:
            super().__init__()

        def embed_text(self, text: str, **kwargs: object) -> list[float]:
            del kwargs
            return service.embed_query(text)

        async def aembed_text(self, text: str, **kwargs: object) -> list[float]:
            del kwargs
            return await asyncio.to_thread(service.embed_query, text)

        def embed_texts(
            self,
            texts: list[str],
            **kwargs: object,
        ) -> list[list[float]]:
            del kwargs
            return service.embed_documents(texts)

        async def aembed_texts(
            self,
            texts: list[str],
            **kwargs: object,
        ) -> list[list[float]]:
            del kwargs
            return await asyncio.to_thread(service.embed_documents, texts)

    return ServiceBackedEmbeddings()


class RagasMetricAdapter:
    def __init__(
        self,
        *,
        provider: EvaluationProvider,
        model: str,
        embeddings: EmbeddingService | None = None,
    ) -> None:
        from openai import AsyncOpenAI
        from instructor.mode import Mode
        from ragas.llms import llm_factory
        from ragas.metrics.collections import (
            AnswerRelevancy,
            AnswerCorrectness,
            ContextPrecision,
            ContextRecall,
            Faithfulness,
        )

        timeout = settings.evaluation_timeout_seconds
        if provider == "ollama":
            client = AsyncOpenAI(
                api_key="ollama",
                base_url=f"{settings.ollama_base_url}/v1",
                timeout=timeout,
                max_retries=0,
            )
        else:
            if settings.gemini_api_key is None:
                raise EvaluationUnavailableError()
            client = AsyncOpenAI(
                api_key=settings.gemini_api_key.get_secret_value(),
                base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
                timeout=timeout,
                max_retries=0,
            )
        self._client = client
        try:
            llm = llm_factory(
                model=model,
                provider="openai",
                client=client,
                adapter="instructor",
                mode=Mode.JSON,
                temperature=0.0,
            )
        except Exception as exc:
            raise EvaluationUnavailableError() from exc

        self._metrics = {
            "faithfulness": Faithfulness(llm=llm),
            "answer_relevancy": AnswerRelevancy(
                llm=llm,
                embeddings=create_evaluation_embeddings(
                    embeddings or embedding_service
                ),
            ),
            "answer_correctness": AnswerCorrectness(
                llm=llm,
                embeddings=create_evaluation_embeddings(
                    embeddings or embedding_service
                ),
            ),
            "context_precision": ContextPrecision(llm=llm),
            "context_recall": ContextRecall(llm=llm),
        }

    async def close(self) -> None:
        await self._client.close()

    async def score(
        self,
        metric_name: EvaluationMetric,
        sample: EvaluationSampleData,
    ) -> float:
        arguments: dict[str, object] = {
            "user_input": sample.user_input or "",
        }
        if metric_name == "answer_relevancy":
            arguments["response"] = sample.response or ""
        elif metric_name == "answer_correctness":
            if sample.reference is None:
                raise ValueError("answer_correctness requires a ground-truth reference.")
            arguments["response"] = sample.response or ""
            arguments["reference"] = sample.reference
        else:
            arguments["retrieved_contexts"] = sample.retrieved_contexts or []
            if metric_name == "faithfulness":
                arguments["response"] = sample.response or ""
            if metric_name in {"context_precision", "context_recall"}:
                if sample.reference is None:
                    raise ValueError(
                        f"{metric_name} requires a ground-truth reference."
                    )
                arguments["reference"] = sample.reference

        result = await self._metrics[metric_name].ascore(**arguments)
        score = float(result.value)
        if not math.isfinite(score):
            raise ValueError("RAGAS returned a non-finite metric score.")
        return min(1.0, max(0.0, score))


def create_ragas_adapter(
    provider: EvaluationProvider,
    model: str,
) -> RagasMetricAdapter:
    return RagasMetricAdapter(provider=provider, model=model)

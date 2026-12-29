import asyncio
import logging
import math
import re
from collections.abc import Callable, Iterable, Sequence
from statistics import fmean
from time import perf_counter
from typing import Protocol
from uuid import uuid4

from instructor.core import InstructorRetryException
from openai import APIConnectionError, APITimeoutError, InternalServerError, RateLimitError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.advanced import PerformanceRecord
from app.models.evaluation import EvaluationResult, EvaluationRun, EvaluationSample
from app.repositories.evaluation_datasets import EvaluationDatasetRepository
from app.repositories.evaluations import EvaluationRepository
from app.schemas.evaluations import (
    EvaluationMetric,
    EvaluationProvider,
    EvaluationRunRequest,
    EvaluationSummaryResponse,
)
from app.services.evaluations.errors import (
    EmptyEvaluationDatasetError,
    EvaluationDatasetNotFoundError,
    EvaluationNotFoundError,
    InvalidEvaluationDatasetError,
)
from app.services.evaluations.ragas_adapter import (
    EvaluationSampleData,
    RagasMetricAdapter,
)
from app.services.rag.pipeline import RAGPipeline, rag_pipeline

logger = logging.getLogger(__name__)
CUSTOM_METRICS = {
    "context_relevance",
    "citation_accuracy",
    "retrieval_hit_rate",
    "retrieval_mrr",
}
TOKEN_PATTERN = re.compile(r"[a-z0-9]+", re.IGNORECASE)
_STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from",
    "how", "in", "is", "it", "of", "on", "or", "that", "the", "this",
    "to", "was", "what", "when", "where", "which", "who", "why", "with",
}
RETRYABLE_SCORER_ERRORS = (
    InstructorRetryException,
    APIConnectionError,
    APITimeoutError,
    InternalServerError,
    RateLimitError,
)


class MetricScorer(Protocol):
    async def score(
        self,
        metric_name: EvaluationMetric,
        sample: EvaluationSampleData,
    ) -> float: ...

    async def close(self) -> None: ...


ScorerFactory = Callable[[EvaluationProvider, str], MetricScorer]


class _UnavailableScorer:
    async def score(
        self,
        metric_name: EvaluationMetric,
        sample: EvaluationSampleData,
    ) -> float:
        del metric_name, sample
        raise RuntimeError("The configured evaluation provider is unavailable.")

    async def close(self) -> None:
        return None


class EvaluationService:
    def __init__(
        self,
        *,
        dataset_repository: EvaluationDatasetRepository | None = None,
        repository: EvaluationRepository | None = None,
        pipeline: RAGPipeline | None = None,
        scorer_factory: ScorerFactory | None = None,
    ) -> None:
        self.dataset_repository = dataset_repository or EvaluationDatasetRepository()
        self.repository = repository or EvaluationRepository()
        self.pipeline = pipeline or rag_pipeline
        self.scorer_factory = scorer_factory or self._create_scorer

    def run(
        self,
        session: Session,
        request: EvaluationRunRequest,
        *,
        progress_callback: Callable[[int, int], None] | None = None,
    ) -> EvaluationRun:
        dataset = self.dataset_repository.get(session, str(request.dataset_id))
        if dataset is None:
            raise EvaluationDatasetNotFoundError()
        samples, sample_count = self.dataset_repository.list_samples(
            session,
            dataset.id,
            offset=0,
            limit=settings.max_evaluation_samples + 1,
        )
        if sample_count == 0:
            raise EmptyEvaluationDatasetError()
        if sample_count > settings.max_evaluation_samples:
            raise InvalidEvaluationDatasetError(
                "The dataset exceeds the configured evaluation sample limit."
            )

        provider = (
            request.evaluation_provider
            or settings.evaluation_provider
            or settings.llm_provider
        )
        model = (
            request.evaluation_model
            or settings.evaluation_model
            or settings.chat_model
        )
        generation_model = request.model or settings.chat_model
        generation_provider = request.model_provider or settings.llm_provider
        evaluation_run = self.repository.create_run(
            session,
            EvaluationRun(
                id=str(uuid4()),
                dataset_id=dataset.id,
                status="running",
                model_provider=generation_provider,
                model_name=generation_model,
                evaluator_provider=provider,
                evaluator_model=model,
                selected_metrics=list(request.metrics),
                total_samples=sample_count,
            ),
        )

        try:
            scorer = self.scorer_factory(provider, model)
        except Exception as exc:
            logger.error(
                "Evaluation scorer initialization failed",
                extra={
                    "evaluation_id": evaluation_run.id,
                    "exception_type": type(exc).__name__,
                },
            )
            scorer = _UnavailableScorer()

        asyncio.run(
            self._evaluate_samples(
                session,
                evaluation_run,
                samples,
                scorer,
                request,
                progress_callback,
            )
        )

        current_run = self.repository.get_run(session, evaluation_run.id)
        if current_run is None:
            raise EvaluationNotFoundError()
        if current_run.failed_samples == current_run.total_samples:
            run_status = "failed"
        elif (
            current_run.failed_samples > 0
            or current_run.completed_samples < current_run.total_samples
            or any(
                result.status == "partial"
                for result in self.repository.get_results(session, evaluation_run.id)
            )
        ):
            run_status = "partial"
        else:
            run_status = "completed"
        return self.repository.finish_run(
            session,
            evaluation_run.id,
            status=run_status,
            error_message=(
                "One or more samples could not be fully evaluated."
                if run_status == "partial"
                else (
                    "No samples could be evaluated successfully."
                    if run_status == "failed"
                    else None
                )
            ),
        )

    async def _evaluate_samples(
        self,
        session: Session,
        evaluation_run: EvaluationRun,
        samples: Sequence[EvaluationSample],
        scorer: MetricScorer,
        request: EvaluationRunRequest,
        progress_callback: Callable[[int, int], None] | None,
    ) -> None:
        try:
            for index, sample in enumerate(samples, start=1):
                result, performance = await self._evaluate_sample(
                    session,
                    evaluation_run,
                    sample,
                    scorer,
                    request,
                )
                self.repository.add_result(
                    session,
                    evaluation_run.id,
                    result,
                    performance,
                )
                if progress_callback is not None:
                    progress_callback(index, len(samples))
        finally:
            try:
                await scorer.close()
            except Exception as exc:
                logger.error(
                    "Evaluation provider cleanup failed",
                    extra={
                        "evaluation_id": evaluation_run.id,
                        "exception_type": type(exc).__name__,
                    },
                )

    async def _evaluate_sample(
        self,
        session: Session,
        evaluation_run: EvaluationRun,
        sample: EvaluationSample,
        scorer: MetricScorer,
        request: EvaluationRunRequest,
    ) -> tuple[EvaluationResult, PerformanceRecord]:
        started = perf_counter()
        answer: str | None = None
        retrieved_contexts: list[str] = []
        score_values: dict[EvaluationMetric, float] = {}
        custom_metric_values: dict[str, float | None] = {}
        issues: list[str] = []

        try:
            rag_result = self.pipeline.query(
                session,
                sample.question,
                top_k=request.top_k,
                similarity_threshold=request.similarity_threshold,
                model=request.model,
                provider=evaluation_run.model_provider,
                retrieval_strategy=request.retrieval_strategy,
                rerank=request.rerank,
                vector_weight=request.vector_weight,
            )
            answer = rag_result.answer
            retrieved_contexts = [
                chunk.content for chunk in rag_result.retrieved_chunks
            ]
        except Exception as exc:
            logger.error(
                "Evaluation sample RAG generation failed",
                extra={
                    "evaluation_id": evaluation_run.id,
                    "sample_id": sample.id,
                    "exception_type": type(exc).__name__,
                },
            )
            result = self._result(
                evaluation_run,
                sample,
                answer=None,
                retrieved_contexts=[],
                scores=score_values,
                custom_metrics=custom_metric_values,
                started=started,
                issues=["RAG generation failed for this sample."],
            )
            return result, self._performance_record(
                evaluation_run,
                sample,
                result,
                rag_result=None,
                evaluation_seconds=None,
            )

        evaluation_started = perf_counter()
        from ragas import EvaluationDataset, SingleTurnSample

        ragas_dataset = EvaluationDataset(
            samples=[
                SingleTurnSample(
                    user_input=sample.question,
                    response=answer,
                    retrieved_contexts=retrieved_contexts,
                    reference=sample.ground_truth,
                    reference_contexts=sample.expected_context,
                )
            ]
        )
        ragas_sample = ragas_dataset.samples[0]
        for metric in request.metrics:
            if metric == "faithfulness" and not retrieved_contexts:
                issues.append("Faithfulness requires retrieved contexts.")
                continue
            if metric in CUSTOM_METRICS:
                score = self._custom_metric(
                    metric,
                    question=sample.question,
                    answer=answer,
                    retrieved_contexts=retrieved_contexts,
                    expected_contexts=sample.expected_context,
                )
                if score is None:
                    issues.append(f"{metric} requires applicable evaluation data.")
                else:
                    score_values[metric] = score
                    custom_metric_values[metric] = score
                continue
            if metric == "answer_correctness" and sample.ground_truth is None:
                issues.append("answer_correctness requires a ground-truth reference.")
                continue
            if metric in {"context_precision", "context_recall"}:
                if sample.ground_truth is None:
                    issues.append(f"{metric} requires a ground-truth reference.")
                    continue
                if not retrieved_contexts:
                    issues.append(f"{metric} requires retrieved contexts.")
                    continue
            try:
                score = await asyncio.wait_for(
                    self._score_with_retries(
                        scorer,
                        metric,
                        ragas_sample,
                        evaluation_run.id,
                        sample.id,
                    ),
                    timeout=settings.evaluation_timeout_seconds,
                )
                if not math.isfinite(score):
                    raise ValueError("RAGAS returned a non-finite metric score.")
                score_values[metric] = min(1.0, max(0.0, float(score)))
            except TimeoutError:
                logger.error(
                    "Evaluation metric timed out",
                    extra={
                        "evaluation_id": evaluation_run.id,
                        "sample_id": sample.id,
                        "metric": metric,
                    },
                )
                issues.append(f"{metric} timed out.")
            except Exception as exc:
                logger.error(
                    "Evaluation metric scoring failed",
                    extra={
                        "evaluation_id": evaluation_run.id,
                        "sample_id": sample.id,
                        "metric": metric,
                        "exception_type": type(exc).__name__,
                    },
                )
                issues.append(
                    self._metric_error_message(metric, exc)
                )

        result = self._result(
            evaluation_run,
            sample,
            answer=answer,
            retrieved_contexts=retrieved_contexts,
            scores=score_values,
            custom_metrics=custom_metric_values,
            started=started,
            issues=issues,
        )
        return result, self._performance_record(
            evaluation_run,
            sample,
            result,
            rag_result=rag_result,
            evaluation_seconds=perf_counter() - evaluation_started,
        )

    async def _score_with_retries(
        self,
        scorer: MetricScorer,
        metric: EvaluationMetric,
        sample: EvaluationSampleData,
        evaluation_id: str,
        sample_id: str,
    ) -> float:
        retry_count = settings.evaluation_metric_retries
        for attempt in range(retry_count + 1):
            try:
                return await scorer.score(metric, sample)
            except RETRYABLE_SCORER_ERRORS as exc:
                if attempt >= retry_count:
                    raise
                delay = settings.evaluation_metric_retry_delay_seconds * (2**attempt)
                logger.warning(
                    "Retrying transient RAGAS metric failure",
                    extra={
                        "evaluation_id": evaluation_id,
                        "sample_id": sample_id,
                        "metric": metric,
                        "attempt": attempt + 1,
                        "exception_type": type(exc).__name__,
                    },
                )
                if delay:
                    await asyncio.sleep(delay)
        raise RuntimeError("RAGAS retry loop ended without a result.")

    @staticmethod
    def _metric_error_message(metric: EvaluationMetric, exc: Exception) -> str:
        if isinstance(exc, RETRYABLE_SCORER_ERRORS):
            attempts = settings.evaluation_metric_retries + 1
            return (
                f"{metric} failed after {attempts} attempts "
                f"({type(exc).__name__})."
            )
        return f"{metric} could not be scored ({type(exc).__name__})."

    @staticmethod
    def _custom_metric(
        metric: str,
        *,
        question: str,
        answer: str,
        retrieved_contexts: list[str],
        expected_contexts: list[str] | None,
    ) -> float | None:
        if metric == "context_relevance":
            if not retrieved_contexts:
                return None
            query_terms = {
                token.casefold()
                for token in TOKEN_PATTERN.findall(question)
                if token.casefold() not in _STOP_WORDS
            }
            if not query_terms:
                return None
            relevance = [
                len(query_terms.intersection(
                    token.casefold() for token in TOKEN_PATTERN.findall(context)
                )) / len(query_terms)
                for context in retrieved_contexts
            ]
            return fmean(relevance)
        if metric == "citation_accuracy":
            if not retrieved_contexts:
                return None
            citations = re.findall(r"\[(\d+)\]", answer)
            if not citations:
                return 0.0
            valid = sum(
                1 <= int(citation) <= len(retrieved_contexts)
                for citation in citations
            )
            return valid / len(citations)
        if metric in {"retrieval_hit_rate", "retrieval_mrr"}:
            if not expected_contexts or not retrieved_contexts:
                return None
            expected_tokens = [
                {
                    token.casefold()
                    for token in TOKEN_PATTERN.findall(context)
                    if token.casefold() not in _STOP_WORDS
                }
                for context in expected_contexts
            ]
            ranks = []
            for rank, retrieved in enumerate(retrieved_contexts, start=1):
                retrieved_tokens = {
                    token.casefold()
                    for token in TOKEN_PATTERN.findall(retrieved)
                    if token.casefold() not in _STOP_WORDS
                }
                if any(
                    expected
                    and (
                        len(expected.intersection(retrieved_tokens)) / len(expected)
                        >= 0.5
                    )
                    for expected in expected_tokens
                ):
                    ranks.append(rank)
            if metric == "retrieval_hit_rate":
                return float(bool(ranks))
            return 1.0 / min(ranks) if ranks else 0.0
        raise ValueError(f"Unsupported custom metric: {metric}")

    @staticmethod
    def _performance_record(
        evaluation_run: EvaluationRun,
        sample: EvaluationSample,
        result: EvaluationResult,
        *,
        rag_result: object | None,
        evaluation_seconds: float | None,
    ) -> PerformanceRecord:
        return PerformanceRecord(
            id=str(uuid4()),
            event_type="evaluation",
            evaluation_run_id=evaluation_run.id,
            sample_id=sample.id,
            model_provider=evaluation_run.model_provider,
            model_name=evaluation_run.model_name,
            evaluator_provider=evaluation_run.evaluator_provider,
            evaluator_model=evaluation_run.evaluator_model,
            retrieval_seconds=(
                getattr(rag_result, "retrieval_seconds", None)
                if rag_result is not None
                else None
            ),
            generation_seconds=(
                getattr(rag_result, "generation_seconds", None)
                if rag_result is not None
                else None
            ),
            evaluation_seconds=evaluation_seconds,
            total_seconds=result.execution_time or 0.0,
            input_tokens=(
                getattr(rag_result, "input_tokens", None)
                if rag_result is not None
                else None
            ),
            output_tokens=(
                getattr(rag_result, "output_tokens", None)
                if rag_result is not None
                else None
            ),
            status=result.status,
        )

    @staticmethod
    def _result(
        evaluation_run: EvaluationRun,
        sample: EvaluationSample,
        *,
        answer: str | None,
        retrieved_contexts: list[str],
        scores: dict[EvaluationMetric, float],
        custom_metrics: dict[str, float | None],
        started: float,
        issues: list[str],
    ) -> EvaluationResult:
        completed_metrics = len(scores)
        expected_metrics = len(evaluation_run.selected_metrics)
        if completed_metrics == expected_metrics:
            status = "completed"
        elif completed_metrics > 0:
            status = "partial"
        else:
            status = "failed"
        return EvaluationResult(
            id=str(uuid4()),
            evaluation_run_id=evaluation_run.id,
            sample_id=sample.id,
            question=sample.question,
            generated_answer=answer,
            reference_answer=sample.ground_truth,
            retrieved_contexts=retrieved_contexts,
            faithfulness_score=scores.get("faithfulness"),
            answer_relevancy_score=scores.get("answer_relevancy"),
            context_precision_score=scores.get("context_precision"),
            context_recall_score=scores.get("context_recall"),
            answer_correctness_score=scores.get("answer_correctness"),
            custom_metrics=custom_metrics,
            execution_time=max(0.0, perf_counter() - started),
            status=status,
            error_message=" ".join(issues)[:1000] if issues else None,
        )

    def list_runs(
        self,
        session: Session,
        *,
        offset: int,
        limit: int,
    ) -> tuple[list[EvaluationRun], int]:
        runs, total = self.repository.list_runs(
            session,
            offset=offset,
            limit=limit,
        )
        return list(runs), total

    def get_run(self, session: Session, evaluation_id: str) -> EvaluationRun:
        run = self.repository.get_run(session, evaluation_id)
        if run is None:
            raise EvaluationNotFoundError()
        return run

    def list_results(
        self,
        session: Session,
        evaluation_id: str,
        *,
        offset: int,
        limit: int,
    ) -> tuple[list[EvaluationResult], int]:
        self.get_run(session, evaluation_id)
        results, total = self.repository.list_results(
            session,
            evaluation_id,
            offset=offset,
            limit=limit,
        )
        return list(results), total

    def summary(
        self,
        session: Session,
        evaluation_id: str,
    ) -> EvaluationSummaryResponse:
        run = self.get_run(session, evaluation_id)
        results = self.repository.get_results(session, evaluation_id)
        return EvaluationSummaryResponse(
            evaluation_id=run.id,
            status=run.status,
            total_samples=run.total_samples,
            completed_samples=run.completed_samples,
            failed_samples=run.failed_samples,
            average_faithfulness=self._average(
                result.faithfulness_score for result in results
            ),
            average_answer_relevancy=self._average(
                result.answer_relevancy_score for result in results
            ),
            average_context_precision=self._average(
                result.context_precision_score for result in results
            ),
            average_context_recall=self._average(
                result.context_recall_score for result in results
            ),
            average_answer_correctness=self._average(
                result.answer_correctness_score for result in results
            ),
            average_custom_metrics={
                metric: self._average(
                    result.custom_metrics.get(metric) for result in results
                )
                for metric in sorted(CUSTOM_METRICS)
            },
            average_execution_time=self._average(
                result.execution_time for result in results
            ),
        )

    @staticmethod
    def _average(values: Iterable[float | None]) -> float | None:
        available = [
            value
            for value in values
            if value is not None and math.isfinite(value)
        ]
        return fmean(available) if available else None

    @staticmethod
    def _create_scorer(
        provider: EvaluationProvider,
        model: str,
    ) -> MetricScorer:
        return RagasMetricAdapter(provider=provider, model=model)


evaluation_service = EvaluationService()

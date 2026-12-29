from collections.abc import Sequence
from uuid import uuid4

from sqlalchemy.orm import Session

from app.models.advanced import ModelComparison, ModelComparisonResult
from app.repositories.advanced import AdvancedRepository, advanced_repository
from app.repositories.evaluation_datasets import EvaluationDatasetRepository
from app.repositories.performance import performance_repository
from app.schemas.advanced import (
    ComparisonRunRequest,
    ModelComparisonListItem,
    ModelComparisonListResponse,
    ModelComparisonResponse,
    ModelExecutionResultResponse,
    ModelSelection,
)
from app.services.advanced.errors import ComparisonNotFoundError
from app.services.advanced.execution import ModelExecution, execute_models
from app.services.evaluations.errors import (
    EmptyEvaluationDatasetError,
    EvaluationDatasetNotFoundError,
)
from app.services.evaluations.runner import EvaluationService, evaluation_service


class ModelComparisonService:
    def __init__(
        self,
        *,
        repository: AdvancedRepository | None = None,
        dataset_repository: EvaluationDatasetRepository | None = None,
        evaluations: EvaluationService | None = None,
    ) -> None:
        self.repository = repository or advanced_repository
        self.dataset_repository = dataset_repository or EvaluationDatasetRepository()
        self.evaluations = evaluations or evaluation_service

    def run(
        self,
        session: Session,
        request: ComparisonRunRequest,
    ) -> ModelComparisonResponse:
        dataset_id = str(request.dataset_id)
        self._require_samples(session, dataset_id)
        comparison = self.repository.create_comparison(
            session,
            ModelComparison(
                id=str(uuid4()),
                dataset_id=dataset_id,
                selected_models=[
                    model.model_dump(mode="json") for model in request.models
                ],
                configuration=request.configuration.model_dump(mode="json"),
                status="running",
            ),
        )

        try:
            outcomes = execute_models(
                session,
                parent_id=comparison.id,
                dataset_id=dataset_id,
                models=request.models,
                configuration=request.configuration,
                service=self.evaluations,
            )
            for outcome in outcomes:
                self.repository.add_comparison_result(
                    session,
                    self._comparison_result(comparison.id, outcome),
                )
        except Exception:
            self.repository.finish_comparison(
                session,
                comparison.id,
                status="failed",
            )
            raise

        stored = self.repository.get_comparison(session, comparison.id)
        if stored is None:
            raise ComparisonNotFoundError()
        terminal_status = self._aggregate_status(stored.results)
        self.repository.finish_comparison(
            session,
            comparison.id,
            status=terminal_status,
        )
        return self._response(session, self.repository.get_comparison(session, comparison.id))

    def list(
        self,
        session: Session,
        *,
        offset: int,
        limit: int,
    ) -> ModelComparisonListResponse:
        comparisons, total = self.repository.list_comparisons(
            session,
            offset=offset,
            limit=limit,
        )
        return ModelComparisonListResponse(
            items=[
                ModelComparisonListItem(
                    id=row.id,
                    dataset_id=row.dataset_id,
                    selected_models=[
                        ModelSelection.model_validate(model)
                        for model in row.selected_models
                    ],
                    status=row.status,
                    created_at=row.created_at,
                    completed_at=row.completed_at,
                )
                for row in comparisons
            ],
            total=total,
            offset=offset,
            limit=limit,
        )

    def get(self, session: Session, comparison_id: str) -> ModelComparisonResponse:
        comparison = self.repository.get_comparison(session, comparison_id)
        if comparison is None:
            raise ComparisonNotFoundError()
        return self._response(session, comparison)

    def _require_samples(self, session: Session, dataset_id: str) -> None:
        dataset = self.dataset_repository.get(session, dataset_id)
        if dataset is None:
            raise EvaluationDatasetNotFoundError()
        _, sample_count = self.dataset_repository.list_samples(
            session,
            dataset_id,
            offset=0,
            limit=1,
        )
        if sample_count == 0:
            raise EmptyEvaluationDatasetError()

    def _response(
        self,
        session: Session,
        comparison: ModelComparison | None,
    ) -> ModelComparisonResponse:
        if comparison is None:
            raise ComparisonNotFoundError()
        return ModelComparisonResponse(
            id=comparison.id,
            dataset_id=comparison.dataset_id,
            selected_models=[
                ModelSelection.model_validate(model)
                for model in comparison.selected_models
            ],
            configuration=comparison.configuration,
            status=comparison.status,
            created_at=comparison.created_at,
            completed_at=comparison.completed_at,
            results=[
                self._result_response(session, result)
                for result in self._ordered_results(comparison)
            ],
        )

    def _result_response(
        self,
        session: Session,
        result: ModelComparisonResult,
    ) -> ModelExecutionResultResponse:
        summary = (
            self.evaluations.summary(session, result.evaluation_run_id)
            if result.evaluation_run_id is not None
            else None
        )
        error_message = result.error_message
        if summary is not None and summary.status == "partial":
            error_message = error_message or "One or more samples have metric failures."
        return ModelExecutionResultResponse(
            id=result.id,
            model_provider=result.model_provider,
            model_name=result.model_name,
            evaluation_run_id=result.evaluation_run_id,
            status=result.status,
            error_message=error_message,
            summary=summary,
            performance=(
                performance_repository.summary_for_run(
                    session,
                    result.evaluation_run_id,
                )
                if result.evaluation_run_id is not None
                else None
            ),
        )

    @staticmethod
    def _comparison_result(
        comparison_id: str,
        outcome: ModelExecution,
    ) -> ModelComparisonResult:
        return ModelComparisonResult(
            id=str(uuid4()),
            comparison_id=comparison_id,
            model_provider=outcome.model.provider,
            model_name=outcome.model.model_name,
            evaluation_run_id=outcome.evaluation_run_id,
            status=outcome.status,
            error_message=outcome.error_message,
        )

    @staticmethod
    def _ordered_results(
        comparison: ModelComparison,
    ) -> Sequence[ModelComparisonResult]:
        results = {
            (result.model_provider, result.model_name): result
            for result in comparison.results
        }
        return [
            results[(item["provider"], item["model_name"])]
            for item in comparison.selected_models
            if (item["provider"], item["model_name"]) in results
        ]

    @staticmethod
    def _aggregate_status(results: Sequence[ModelComparisonResult]) -> str:
        if results and all(result.status == "failed" for result in results):
            return "failed"
        if any(result.status != "completed" for result in results):
            return "partial"
        return "completed"


model_comparison_service = ModelComparisonService()

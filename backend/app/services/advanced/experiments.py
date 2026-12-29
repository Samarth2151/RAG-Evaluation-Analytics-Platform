from collections.abc import Sequence
from collections.abc import Callable
from uuid import uuid4

from sqlalchemy.orm import Session

from app.models.advanced import Experiment, ExperimentResult
from app.repositories.advanced import AdvancedRepository, advanced_repository
from app.repositories.evaluation_datasets import EvaluationDatasetRepository
from app.repositories.performance import performance_repository
from app.schemas.advanced import (
    ExperimentCreateRequest,
    ExperimentConfiguration,
    ExperimentListItem,
    ExperimentListResponse,
    ExperimentResponse,
    ModelExecutionResultResponse,
    ModelSelection,
)
from app.services.advanced.errors import ExperimentConflictError, ExperimentNotFoundError
from app.services.advanced.execution import ModelExecution, execute_models
from app.services.evaluations.errors import (
    EmptyEvaluationDatasetError,
    EvaluationDatasetNotFoundError,
)
from app.services.evaluations.runner import EvaluationService, evaluation_service


class ExperimentService:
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

    def create(
        self,
        session: Session,
        request: ExperimentCreateRequest,
    ) -> ExperimentResponse:
        dataset_id = str(request.dataset_id)
        if self.dataset_repository.get(session, dataset_id) is None:
            raise EvaluationDatasetNotFoundError()
        experiment = self.repository.create_experiment(
            session,
            Experiment(
                id=str(uuid4()),
                name=request.name,
                description=request.description,
                dataset_id=dataset_id,
                selected_models=[
                    model.model_dump(mode="json") for model in request.models
                ],
                configuration=request.configuration.model_dump(mode="json"),
                status="created",
            ),
        )
        return self._response(session, experiment)

    def list(
        self,
        session: Session,
        *,
        offset: int,
        limit: int,
    ) -> ExperimentListResponse:
        experiments, total = self.repository.list_experiments(
            session,
            offset=offset,
            limit=limit,
        )
        return ExperimentListResponse(
            items=[
                ExperimentListItem(
                    id=experiment.id,
                    name=experiment.name,
                    description=experiment.description,
                    dataset_id=experiment.dataset_id,
                    selected_models=[
                        ModelSelection.model_validate(model)
                        for model in experiment.selected_models
                    ],
                    status=experiment.status,
                    created_at=experiment.created_at,
                    started_at=experiment.started_at,
                    completed_at=experiment.completed_at,
                    error_message=experiment.error_message,
                )
                for experiment in experiments
            ],
            total=total,
            offset=offset,
            limit=limit,
        )

    def get(self, session: Session, experiment_id: str) -> ExperimentResponse:
        experiment = self._require_experiment(session, experiment_id)
        return self._response(session, experiment)

    def results(
        self,
        session: Session,
        experiment_id: str,
    ) -> Sequence[ModelExecutionResultResponse]:
        experiment = self._require_experiment(session, experiment_id)
        return [
            self._result_response(session, result)
            for result in experiment.results
        ]

    def run(
        self,
        session: Session,
        experiment_id: str,
        *,
        progress_callback: Callable[[int, int], None] | None = None,
    ) -> ExperimentResponse:
        experiment = self._require_experiment(session, experiment_id)
        self._require_samples(session, experiment.dataset_id)
        if not self.repository.claim_experiment(session, experiment_id):
            current = self._require_experiment(session, experiment_id)
            if current.status == "running":
                raise ExperimentConflictError(
                    "This experiment is already running; duplicate execution is blocked."
                )
            raise ExperimentConflictError(
                "Only an experiment that has not started can be executed."
            )

        models = [ModelSelection.model_validate(item) for item in experiment.selected_models]
        configuration = ExperimentConfiguration.model_validate(
            experiment.configuration
        )
        try:
            total_models = len(models)
            for index, outcome in enumerate(execute_models(
                session,
                parent_id=experiment.id,
                dataset_id=experiment.dataset_id,
                models=models,
                configuration=configuration,
                service=self.evaluations,
            ), start=1):
                self.repository.add_experiment_result(
                    session,
                    self._experiment_result(experiment.id, outcome),
                )
                if progress_callback is not None:
                    progress_callback(index, total_models)
        except Exception as exc:
            safe_message = f"Experiment execution failed ({type(exc).__name__})."
            self.repository.finish_experiment(
                session,
                experiment_id,
                status="failed",
                error_message=safe_message,
            )
            raise

        current = self._require_experiment(session, experiment_id)
        terminal_status = self._aggregate_status(current.results)
        self.repository.finish_experiment(
            session,
            experiment_id,
            status=terminal_status,
        )
        return self.get(session, experiment_id)

    def cancel(self, session: Session, experiment_id: str) -> ExperimentResponse:
        self._require_experiment(session, experiment_id)
        if not self.repository.cancel_experiment(session, experiment_id):
            current = self._require_experiment(session, experiment_id)
            if current.status == "running":
                raise ExperimentConflictError(
                    "A running synchronous experiment cannot be interrupted safely."
                )
            raise ExperimentConflictError(
                "Only an experiment that has not started can be cancelled."
            )
        return self.get(session, experiment_id)

    def delete(self, session: Session, experiment_id: str) -> None:
        experiment = self._require_experiment(session, experiment_id)
        if experiment.status == "running":
            raise ExperimentConflictError(
                "A running experiment cannot be deleted."
            )
        if not self.repository.delete_experiment(session, experiment_id):
            raise ExperimentConflictError(
                "The experiment changed state and could not be deleted."
            )

    def _require_samples(self, session: Session, dataset_id: str) -> None:
        if self.dataset_repository.get(session, dataset_id) is None:
            raise EvaluationDatasetNotFoundError()
        _, sample_count = self.dataset_repository.list_samples(
            session,
            dataset_id,
            offset=0,
            limit=1,
        )
        if sample_count == 0:
            raise EmptyEvaluationDatasetError()

    def _require_experiment(self, session: Session, experiment_id: str) -> Experiment:
        experiment = self.repository.get_experiment(session, experiment_id)
        if experiment is None:
            raise ExperimentNotFoundError()
        return experiment

    def _response(self, session: Session, experiment: Experiment) -> ExperimentResponse:
        return ExperimentResponse(
            id=experiment.id,
            name=experiment.name,
            description=experiment.description,
            dataset_id=experiment.dataset_id,
            selected_models=[
                ModelSelection.model_validate(model)
                for model in experiment.selected_models
            ],
            configuration=experiment.configuration,
            status=experiment.status,
            created_at=experiment.created_at,
            started_at=experiment.started_at,
            completed_at=experiment.completed_at,
            error_message=experiment.error_message,
            results=[
                self._result_response(session, result)
                for result in self._ordered_results(experiment)
            ],
        )

    def _result_response(
        self,
        session: Session,
        result: ExperimentResult,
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
    def _experiment_result(
        experiment_id: str,
        outcome: ModelExecution,
    ) -> ExperimentResult:
        return ExperimentResult(
            id=str(uuid4()),
            experiment_id=experiment_id,
            model_provider=outcome.model.provider,
            model_name=outcome.model.model_name,
            evaluation_run_id=outcome.evaluation_run_id,
            status=outcome.status,
            error_message=outcome.error_message,
        )

    @staticmethod
    def _ordered_results(experiment: Experiment) -> Sequence[ExperimentResult]:
        results = {
            (result.model_provider, result.model_name): result
            for result in experiment.results
        }
        return [
            results[(item["provider"], item["model_name"])]
            for item in experiment.selected_models
            if (item["provider"], item["model_name"]) in results
        ]

    @staticmethod
    def _aggregate_status(results: Sequence[ExperimentResult]) -> str:
        if results and all(result.status == "failed" for result in results):
            return "failed"
        if any(result.status != "completed" for result in results):
            return "partial"
        return "completed"


experiment_service = ExperimentService()

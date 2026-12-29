import logging
from collections.abc import Iterator
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.errors import ApplicationError
from app.schemas.advanced import ExperimentConfiguration, ModelSelection
from app.schemas.evaluations import EvaluationRunRequest
from app.services.evaluations.runner import EvaluationService, evaluation_service

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ModelExecution:
    model: ModelSelection
    evaluation_run_id: str | None
    status: str
    error_message: str | None


def execute_models(
    session: Session,
    *,
    parent_id: str,
    dataset_id: str,
    models: list[ModelSelection],
    configuration: ExperimentConfiguration,
    service: EvaluationService = evaluation_service,
) -> Iterator[ModelExecution]:
    for model in models:
        try:
            evaluation_run = service.run(
                session,
                EvaluationRunRequest(
                    dataset_id=UUID(dataset_id),
                    metrics=configuration.metrics,
                    top_k=configuration.top_k,
                    similarity_threshold=configuration.similarity_threshold,
                    retrieval_strategy=configuration.retrieval_strategy,
                    rerank=configuration.rerank,
                    vector_weight=configuration.vector_weight,
                    model=model.model_name,
                    model_provider=model.provider,
                    evaluation_provider=configuration.evaluation_provider,
                    evaluation_model=configuration.evaluation_model,
                ),
            )
        except SQLAlchemyError:
            session.rollback()
            raise
        except ApplicationError as exc:
            logger.error(
                "Model evaluation configuration failed",
                extra={
                    "experiment_id": parent_id,
                    "model_provider": model.provider,
                    "model_name": model.model_name,
                    "exception_type": type(exc).__name__,
                },
            )
            yield ModelExecution(
                model=model,
                evaluation_run_id=None,
                status="failed",
                error_message=exc.public_message,
            )
        except Exception as exc:
            session.rollback()
            logger.error(
                "Model evaluation execution failed",
                extra={
                    "experiment_id": parent_id,
                    "model_provider": model.provider,
                    "model_name": model.model_name,
                    "exception_type": type(exc).__name__,
                },
            )
            yield ModelExecution(
                model=model,
                evaluation_run_id=None,
                status="failed",
                error_message=f"Evaluation execution failed ({type(exc).__name__}).",
            )
        else:
            yield ModelExecution(
                model=model,
                evaluation_run_id=evaluation_run.id,
                status=evaluation_run.status,
                error_message=evaluation_run.error_message,
            )

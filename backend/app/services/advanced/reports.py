import csv
import io
import json
import re
from collections.abc import Iterator
from datetime import datetime, timezone
from html import escape
from typing import Any, Literal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import session as database_session
from app.models.advanced import (
    ExperimentResult,
    ModelComparisonResult,
    PerformanceRecord,
)
from app.models.evaluation import (
    EvaluationDatasetRecord,
    EvaluationResult,
    EvaluationSample,
)
from app.repositories.advanced import advanced_repository
from app.repositories.evaluations import EvaluationRepository
from app.schemas.evaluations import EvaluationResultResponse
from app.services.advanced.errors import ComparisonNotFoundError, ExperimentNotFoundError
from app.services.evaluations.errors import EvaluationDatasetNotFoundError
from app.services.evaluations.runner import EvaluationService, evaluation_service

ReportKind = Literal["evaluation", "comparison", "experiment"]
CSV_FIELDS = [
    "evaluation_id",
    "dataset_id",
    "model_provider",
    "model_name",
    "model_status",
    "question",
    "generated_answer",
    "reference_answer",
    "retrieved_contexts",
    "faithfulness",
    "answer_relevancy",
    "context_precision",
    "context_recall",
    "sample_status",
    "error_message",
    "execution_time_seconds",
]
_SPREADSHEET_FORMULA_PREFIX = re.compile(r"^[\s\x00-\x1f]*[=+\-@]")


class ReportService:
    def __init__(
        self,
        *,
        evaluations: EvaluationService | None = None,
        evaluation_repository: EvaluationRepository | None = None,
    ) -> None:
        self.evaluations = evaluations or evaluation_service
        self.evaluation_repository = (
            evaluation_repository or EvaluationRepository()
        )

    def evaluation_metadata(self, session: Session, evaluation_id: str) -> dict[str, Any]:
        run = self.evaluations.get_run(session, evaluation_id)
        dataset = session.get(EvaluationDatasetRecord, run.dataset_id)
        if dataset is None:
            raise EvaluationDatasetNotFoundError()
        summary = self.evaluations.summary(session, evaluation_id)
        return {
            "project": "RAG Evaluation & Analytics Platform",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "evaluation": {
                "id": run.id,
                "dataset_id": run.dataset_id,
                "status": run.status,
                "model_provider": run.model_provider,
                "model_name": run.model_name,
                "evaluator_provider": run.evaluator_provider,
                "evaluator_model": run.evaluator_model,
                "selected_metrics": run.selected_metrics,
                "total_samples": run.total_samples,
                "completed_samples": run.completed_samples,
                "failed_samples": run.failed_samples,
                "created_at": run.created_at,
                "started_at": run.started_at,
                "completed_at": run.completed_at,
                "error_message": run.error_message,
            },
            "dataset": self._dataset_metadata(session, dataset),
            "summary": summary.model_dump(mode="json"),
            "performance": self._run_performance(session, evaluation_id),
        }

    def comparison_metadata(
        self,
        session: Session,
        comparison_id: str,
    ) -> dict[str, Any]:
        comparison = advanced_repository.get_comparison(session, comparison_id)
        if comparison is None:
            raise ComparisonNotFoundError()
        dataset = session.get(EvaluationDatasetRecord, comparison.dataset_id)
        if dataset is None:
            raise EvaluationDatasetNotFoundError()
        models = [
            self._model_result_metadata(
                session,
                result,
                dataset_id=comparison.dataset_id,
            )
            for result in self._ordered_results(
                comparison.results,
                comparison.selected_models,
            )
        ]
        return {
            "project": "RAG Evaluation & Analytics Platform",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "comparison": {
                "id": comparison.id,
                "dataset_id": comparison.dataset_id,
                "status": comparison.status,
                "configuration": comparison.configuration,
                "selected_models": comparison.selected_models,
                "created_at": comparison.created_at,
                "completed_at": comparison.completed_at,
            },
            "dataset": self._dataset_metadata(session, dataset),
            "models": models,
        }

    def experiment_metadata(
        self,
        session: Session,
        experiment_id: str,
    ) -> dict[str, Any]:
        experiment = advanced_repository.get_experiment(session, experiment_id)
        if experiment is None:
            raise ExperimentNotFoundError()
        dataset = session.get(EvaluationDatasetRecord, experiment.dataset_id)
        if dataset is None:
            raise EvaluationDatasetNotFoundError()
        models = [
            self._model_result_metadata(
                session,
                result,
                dataset_id=experiment.dataset_id,
            )
            for result in self._ordered_results(
                experiment.results,
                experiment.selected_models,
            )
        ]
        return {
            "project": "RAG Evaluation & Analytics Platform",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "experiment": {
                "id": experiment.id,
                "name": experiment.name,
                "description": experiment.description,
                "dataset_id": experiment.dataset_id,
                "status": experiment.status,
                "selected_models": experiment.selected_models,
                "configuration": experiment.configuration,
                "created_at": experiment.created_at,
                "started_at": experiment.started_at,
                "completed_at": experiment.completed_at,
                "error_message": experiment.error_message,
            },
            "dataset": self._dataset_metadata(session, dataset),
            "models": models,
        }

    def stream_csv(self, kind: ReportKind, resource_id: str) -> Iterator[str]:
        with database_session.SessionLocal() as session:
            metadata = self._metadata(session, kind, resource_id)
            yield self._csv_line(CSV_FIELDS)
            if kind == "evaluation":
                evaluation = metadata["evaluation"]
                yield from self._csv_evaluation_rows(
                    session,
                    evaluation["id"],
                    dataset_id=evaluation["dataset_id"],
                    provider=evaluation["model_provider"],
                    model=evaluation["model_name"],
                    status=evaluation["status"],
                )
            else:
                parent = metadata[kind]
                for model in metadata["models"]:
                    evaluation_id = model["evaluation_run_id"]
                    if evaluation_id is None:
                        yield self._csv_line(
                            self._csv_values(
                                metadata,
                                model,
                                result=None,
                                evaluation_id="",
                            )
                        )
                        continue
                    yield from self._csv_evaluation_rows(
                        session,
                        evaluation_id,
                        dataset_id=parent["dataset_id"],
                        provider=model["model_provider"],
                        model=model["model_name"],
                        status=model["status"],
                    )

    def stream_json(self, kind: ReportKind, resource_id: str) -> Iterator[str]:
        with database_session.SessionLocal() as session:
            metadata = self._metadata(session, kind, resource_id)
            if kind == "evaluation":
                prefix = json.dumps(
                    metadata,
                    ensure_ascii=False,
                    separators=(",", ":"),
                    default=str,
                )[:-1]
                yield f'{prefix},"results":['
                evaluation_id = metadata["evaluation"]["id"]
                yield from self._json_result_rows(session, evaluation_id)
                yield "]}"
                return

            parent_key = "comparison" if kind == "comparison" else "experiment"
            parent = {
                "project": metadata["project"],
                "generated_at": metadata["generated_at"],
                parent_key: metadata[parent_key],
                "dataset": metadata["dataset"],
            }
            prefix = json.dumps(
                parent,
                ensure_ascii=False,
                separators=(",", ":"),
                default=str,
            )[:-1]
            yield f'{prefix},"models":['
            for index, model in enumerate(metadata["models"]):
                if index:
                    yield ","
                encoded = json.dumps(
                    model,
                    ensure_ascii=False,
                    separators=(",", ":"),
                    default=str,
                )[:-1]
                yield f'{encoded},"sample_results":['
                evaluation_id = model["evaluation_run_id"]
                if evaluation_id is not None:
                    yield from self._json_result_rows(session, evaluation_id)
                yield "]}"
            yield "]}"

    def create_pdf(self, kind: ReportKind, metadata: dict[str, Any]) -> bytes:
        from reportlab.lib import colors
        from reportlab.lib.enums import TA_LEFT
        from reportlab.lib.pagesizes import letter
        from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
        from reportlab.lib.units import inch
        from reportlab.platypus import (
            Paragraph,
            SimpleDocTemplate,
            Spacer,
        )

        buffer = io.BytesIO()
        document = SimpleDocTemplate(
            buffer,
            pagesize=letter,
            rightMargin=0.55 * inch,
            leftMargin=0.55 * inch,
            topMargin=0.55 * inch,
            bottomMargin=0.55 * inch,
            title=f"RAG evaluation {kind} report",
            author="RAG Evaluation & Analytics Platform",
        )
        styles = getSampleStyleSheet()
        styles.add(
            ParagraphStyle(
                name="ReportTitle",
                parent=styles["Title"],
                textColor=colors.HexColor("#27357a"),
                alignment=TA_LEFT,
                spaceAfter=8,
            )
        )
        styles.add(
            ParagraphStyle(
                name="ReportSmall",
                parent=styles["BodyText"],
                fontSize=8,
                leading=11,
                textColor=colors.HexColor("#526078"),
            )
        )
        story = [
            Paragraph(
                "RAG Evaluation &amp; Analytics Platform",
                styles["ReportSmall"],
            ),
            Paragraph(
                f"{kind.title()} report",
                styles["ReportTitle"],
            ),
            Paragraph(
                f"Generated {escape(str(metadata['generated_at']))}",
                styles["ReportSmall"],
            ),
            Spacer(1, 0.18 * inch),
        ]
        if kind == "evaluation":
            evaluation = metadata["evaluation"]
            summary = metadata["summary"]
            story.extend(
                self._pdf_section(
                    "Evaluation overview",
                    [
                        ("Evaluation ID", evaluation["id"]),
                        (
                            "Dataset",
                            f"{metadata['dataset']['name']} · "
                            f"{metadata['dataset']['sample_count']} samples",
                        ),
                        ("Status", evaluation["status"]),
                        (
                            "Generation model",
                            f"{evaluation['model_provider']} · {evaluation['model_name']}",
                        ),
                        (
                            "Judge model",
                            f"{evaluation['evaluator_provider']} · {evaluation['evaluator_model']}",
                        ),
                        (
                            "Samples",
                            f"{summary['completed_samples']} completed · "
                            f"{summary['failed_samples']} failed · "
                            f"{summary['total_samples']} total",
                        ),
                    ],
                    styles,
                )
            )
            story.extend(self._metric_table(summary, styles))
            story.extend(self._performance_table(metadata["performance"], styles))
        else:
            parent_key = "comparison" if kind == "comparison" else "experiment"
            parent = metadata[parent_key]
            overview_rows = [
                ("ID", parent["id"]),
                (
                    "Dataset",
                    f"{metadata['dataset']['name']} · "
                    f"{metadata['dataset']['sample_count']} samples",
                ),
                ("Status", parent["status"]),
            ]
            if kind == "experiment":
                overview_rows.insert(0, ("Experiment", parent["name"]))
                if parent["description"]:
                    overview_rows.append(("Description", parent["description"]))
            story.extend(
                self._pdf_section(
                    f"{kind.title()} overview",
                    overview_rows,
                    styles,
                )
            )
            story.append(Paragraph("Model results", styles["Heading2"]))
            story.append(self._model_table(metadata["models"], styles))
        document.build(story)
        return buffer.getvalue()

    def _metadata(
        self,
        session: Session,
        kind: ReportKind,
        resource_id: str,
    ) -> dict[str, Any]:
        if kind == "evaluation":
            return self.evaluation_metadata(session, resource_id)
        if kind == "comparison":
            return self.comparison_metadata(session, resource_id)
        return self.experiment_metadata(session, resource_id)

    def _csv_evaluation_rows(
        self,
        session: Session,
        evaluation_id: str,
        *,
        dataset_id: str,
        provider: str,
        model: str,
        status: str,
    ) -> Iterator[str]:
        offset = 0
        page_size = 100
        while True:
            results, total = self.evaluation_repository.list_results(
                session,
                evaluation_id,
                offset=offset,
                limit=page_size,
            )
            for result in results:
                yield self._csv_line(
                    self._csv_values(
                        {
                            "dataset_id": dataset_id,
                        },
                        {
                            "model_provider": provider,
                            "model_name": model,
                            "status": status,
                            "evaluation_run_id": evaluation_id,
                        },
                        result=result,
                        evaluation_id=evaluation_id,
                    )
                )
            offset += len(results)
            if not results or offset >= total:
                return

    def _json_result_rows(
        self,
        session: Session,
        evaluation_id: str,
    ) -> Iterator[str]:
        offset = 0
        page_size = 100
        first = True
        while True:
            results, total = self.evaluation_repository.list_results(
                session,
                evaluation_id,
                offset=offset,
                limit=page_size,
            )
            for result in results:
                if not first:
                    yield ","
                yield json.dumps(
                    EvaluationResultResponse.model_validate(result).model_dump(
                        mode="json"
                    ),
                    ensure_ascii=False,
                    separators=(",", ":"),
                )
                first = False
            offset += len(results)
            if not results or offset >= total:
                return

    @staticmethod
    def _csv_values(
        parent: dict[str, Any],
        model: dict[str, Any],
        *,
        result: EvaluationResult | None,
        evaluation_id: str,
    ) -> list[object]:
        if result is None:
            result_values: list[object] = [""] * 10
        else:
            result_values = [
                result.question,
                result.generated_answer or "",
                result.reference_answer or "",
                json.dumps(result.retrieved_contexts, ensure_ascii=False),
                result.faithfulness_score,
                result.answer_relevancy_score,
                result.context_precision_score,
                result.context_recall_score,
                result.status,
                result.error_message or "",
            ]
        if result is None:
            sample_status = model.get("status", "")
            error_message = model.get("error_message") or ""
            result_values[8] = sample_status
            result_values[9] = error_message
        return [
            evaluation_id or model.get("evaluation_run_id") or "",
            parent.get("dataset_id", ""),
            model.get("model_provider", ""),
            model.get("model_name", ""),
            model.get("status", ""),
            *result_values[:9],
            result_values[9],
            result.execution_time if result is not None else "",
        ]

    @staticmethod
    def _csv_line(values: list[object]) -> str:
        buffer = io.StringIO(newline="")
        safe_values = [
            f"'{value}"
            if isinstance(value, str)
            and _SPREADSHEET_FORMULA_PREFIX.match(value)
            else value
            for value in values
        ]
        csv.writer(buffer, lineterminator="\r\n").writerow(safe_values)
        return buffer.getvalue()

    def _model_result_metadata(
        self,
        session: Session,
        result: ModelComparisonResult | ExperimentResult,
        *,
        dataset_id: str,
    ) -> dict[str, Any]:
        summary = (
            self.evaluations.summary(session, result.evaluation_run_id).model_dump(
                mode="json"
            )
            if result.evaluation_run_id is not None
            else None
        )
        error_message = result.error_message
        if summary is not None and summary["status"] == "partial":
            error_message = error_message or "One or more samples have metric failures."
        return {
            "id": result.id,
            "model_provider": result.model_provider,
            "model_name": result.model_name,
            "evaluation_run_id": result.evaluation_run_id,
            "status": result.status,
            "error_message": error_message,
            "summary": summary,
            "performance": (
                self._run_performance(session, result.evaluation_run_id)
                if result.evaluation_run_id is not None
                else None
            ),
            "dataset_id": dataset_id,
        }

    @staticmethod
    def _ordered_results(
        results: list[ModelComparisonResult | ExperimentResult],
        selected_models: list[dict[str, str]],
    ) -> list[ModelComparisonResult | ExperimentResult]:
        by_model = {
            (result.model_provider, result.model_name): result for result in results
        }
        return [
            by_model[(model["provider"], model["model_name"])]
            for model in selected_models
            if (model["provider"], model["model_name"]) in by_model
        ]

    @staticmethod
    def _dataset_metadata(
        session: Session,
        dataset: EvaluationDatasetRecord,
    ) -> dict[str, Any]:
        return {
            "id": dataset.id,
            "name": dataset.name,
            "description": dataset.description,
            "sample_count": session.scalar(
                select(func.count(EvaluationSample.id)).where(
                    EvaluationSample.dataset_id == dataset.id
                )
            )
            or 0,
        }

    @staticmethod
    def _run_performance(session: Session, evaluation_id: str) -> dict[str, Any]:
        row = session.execute(
            select(
                func.count(PerformanceRecord.id),
                func.avg(PerformanceRecord.retrieval_seconds),
                func.avg(PerformanceRecord.generation_seconds),
                func.avg(PerformanceRecord.evaluation_seconds),
                func.avg(PerformanceRecord.total_seconds),
                func.avg(PerformanceRecord.input_tokens),
                func.avg(PerformanceRecord.output_tokens),
            ).where(
                PerformanceRecord.evaluation_run_id == evaluation_id,
                PerformanceRecord.event_type == "evaluation",
            )
        ).one()
        return {
            "sample_count": row[0],
            "average_retrieval_seconds": row[1],
            "average_generation_seconds": row[2],
            "average_evaluation_seconds": row[3],
            "average_total_seconds": row[4],
            "average_input_tokens": row[5],
            "average_output_tokens": row[6],
        }

    @staticmethod
    def _pdf_section(
        title: str,
        rows: list[tuple[str, object]],
        styles: Any,
    ) -> Any:
        from reportlab.lib import colors
        from reportlab.platypus import Paragraph, Spacer, Table, TableStyle

        data = [
            [
                Paragraph(escape(label), styles["ReportSmall"]),
                Paragraph(escape(str(value)), styles["BodyText"]),
            ]
            for label, value in rows
        ]
        return [
            Paragraph(escape(title), styles["Heading2"]),
            Table(
                data,
                colWidths=[1.6 * 72, 5.2 * 72],
                style=TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#edf1fa")),
                        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#d8deea")),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("LEFTPADDING", (0, 0), (-1, -1), 7),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                        ("TOPPADDING", (0, 0), (-1, -1), 6),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ]
                ),
            ),
            Spacer(1, 0.16 * 72),
        ]

    @staticmethod
    def _metric_table(summary: dict[str, Any], styles: Any) -> Any:
        from reportlab.lib import colors
        from reportlab.platypus import Paragraph, Table, TableStyle

        metrics = (
            ("Faithfulness", "average_faithfulness"),
            ("Answer relevancy", "average_answer_relevancy"),
            ("Context precision", "average_context_precision"),
            ("Context recall", "average_context_recall"),
        )
        table = Table(
            [
                ["Metric", "Score · scale 0–1"],
                *[
                    [
                        Paragraph(label, styles["BodyText"]),
                        (
                            "Unavailable"
                            if summary[key] is None
                            else f"{summary[key]:.3f}"
                        ),
                    ]
                    for label, key in metrics
                ],
            ],
            colWidths=[3.4 * 72, 3.4 * 72],
        )
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#27357a")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#d8deea")),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 8),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                    ("TOPPADDING", (0, 0), (-1, -1), 7),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                ]
            )
        )
        return [Paragraph("Metric summary", styles["Heading2"]), table]

    @staticmethod
    def _performance_table(performance: dict[str, Any], styles: Any) -> Any:
        rows = [
            ("Average retrieval", performance["average_retrieval_seconds"]),
            ("Average generation", performance["average_generation_seconds"]),
            ("Average evaluation", performance["average_evaluation_seconds"]),
            ("Average total duration", performance["average_total_seconds"]),
            ("Average input tokens", performance["average_input_tokens"]),
            ("Average output tokens", performance["average_output_tokens"]),
        ]
        formatted = [
            (
                label,
                "Unavailable"
                if value is None
                else f"{value:.3f}" + (" tokens" if "tokens" in label.lower() else " s"),
            )
            for label, value in rows
        ]
        return ReportService._pdf_section("Performance", formatted, styles)

    @staticmethod
    def _model_table(models: list[dict[str, Any]], styles: Any) -> Any:
        from reportlab.lib import colors
        from reportlab.platypus import Paragraph, Table, TableStyle

        headings = [
            "Model",
            "Status",
            "Faithfulness",
            "Answer relevance",
            "Precision",
            "Recall",
            "Avg total · s",
        ]
        rows: list[list[Any]] = [headings]
        for model in models:
            summary = model["summary"] or {}
            performance = model["performance"] or {}
            rows.append(
                [
                    Paragraph(
                        escape(f"{model['model_provider']} · {model['model_name']}"),
                        styles["ReportSmall"],
                    ),
                    model["status"],
                    *[
                        "—" if summary.get(field) is None else f"{summary[field]:.3f}"
                        for field in (
                            "average_faithfulness",
                            "average_answer_relevancy",
                            "average_context_precision",
                            "average_context_recall",
                        )
                    ],
                    (
                        "—"
                        if performance.get("average_total_seconds") is None
                        else f"{performance['average_total_seconds']:.2f}"
                    ),
                ]
            )
        table = Table(
            rows,
            repeatRows=1,
            colWidths=[1.65 * 72, 0.62 * 72, 0.68 * 72, 0.85 * 72, 0.62 * 72, 0.58 * 72, 0.8 * 72],
        )
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#27357a")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#d8deea")),
                    ("FONTSIZE", (0, 0), (-1, -1), 7),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 4),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        return table


report_service = ReportService()

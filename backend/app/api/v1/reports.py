from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends
from fastapi.responses import Response, StreamingResponse
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.services.advanced.reports import ReportKind, report_service

router = APIRouter(prefix="/reports")


def _download_headers(kind: ReportKind, resource_id: str, extension: str) -> dict[str, str]:
    return {
        "Content-Disposition": (
            f'attachment; filename="{kind}-{resource_id}.{extension}"'
        )
    }


def _export(
    kind: ReportKind,
    resource_id: str,
    export_format: Literal["csv", "json", "pdf"],
    session: Session,
) -> Response:
    if kind == "evaluation":
        metadata = report_service.evaluation_metadata(session, resource_id)
    elif kind == "comparison":
        metadata = report_service.comparison_metadata(session, resource_id)
    else:
        metadata = report_service.experiment_metadata(session, resource_id)

    headers = _download_headers(kind, resource_id, export_format)
    if export_format == "csv":
        return StreamingResponse(
            report_service.stream_csv(kind, resource_id),
            media_type="text/csv",
            headers=headers,
        )
    if export_format == "json":
        return StreamingResponse(
            report_service.stream_json(kind, resource_id),
            media_type="application/json",
            headers=headers,
        )
    return Response(
        content=report_service.create_pdf(kind, metadata),
        media_type="application/pdf",
        headers=headers,
    )


@router.get("/evaluations/{evaluation_id}/{export_format}")
def export_evaluation(
    evaluation_id: UUID,
    export_format: Literal["csv", "json", "pdf"],
    session: Annotated[Session, Depends(get_db)],
) -> Response:
    return _export("evaluation", str(evaluation_id), export_format, session)


@router.get("/comparisons/{comparison_id}/{export_format}")
def export_comparison(
    comparison_id: UUID,
    export_format: Literal["csv", "json", "pdf"],
    session: Annotated[Session, Depends(get_db)],
) -> Response:
    return _export("comparison", str(comparison_id), export_format, session)


@router.get("/experiments/{experiment_id}/{export_format}")
def export_experiment(
    experiment_id: UUID,
    export_format: Literal["csv", "json", "pdf"],
    session: Annotated[Session, Depends(get_db)],
) -> Response:
    return _export("experiment", str(experiment_id), export_format, session)

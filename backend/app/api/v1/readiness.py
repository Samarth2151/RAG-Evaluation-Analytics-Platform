from fastapi import APIRouter, Response, status

from app.core.config import settings
from app.schemas.system import ReadinessResponse
from app.services.system import system_status_service

router = APIRouter()


@router.get("/ready", response_model=ReadinessResponse)
def readiness_check(response: Response) -> ReadinessResponse:
    database_status = system_status_service.get_database_status()
    ollama_status = system_status_service.get_ollama_status()
    ready = database_status == "connected"
    if not ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return ReadinessResponse(
        status="ready" if ready else "not_ready",
        api_version=settings.api_prefix.rsplit("/", 1)[-1],
        database=database_status,
        ollama=ollama_status,
    )

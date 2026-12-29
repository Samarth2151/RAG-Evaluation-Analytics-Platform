from fastapi import APIRouter, Response, status

from app.core.config import settings
from app.schemas.system import HealthResponse
from app.services.system import system_status_service

router = APIRouter()


@router.get("/health", response_model=HealthResponse)
def health_check(response: Response) -> HealthResponse:
    database_status = system_status_service.get_database_status()
    ollama_status = system_status_service.get_ollama_status()
    database_connected = database_status == "connected"
    if not database_connected:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return HealthResponse(
        status="ok" if database_connected else "degraded",
        api_version=settings.api_prefix.rsplit("/", 1)[-1],
        database=database_status,
        ollama=ollama_status,
    )

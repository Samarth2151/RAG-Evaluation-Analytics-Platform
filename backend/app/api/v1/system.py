from fastapi import APIRouter

from app.core.config import settings
from app.schemas.system import (
    ApplicationInfoResponse,
    ConfigurationStatusResponse,
)

router = APIRouter()


@router.get("/info", response_model=ApplicationInfoResponse)
def application_info() -> ApplicationInfoResponse:
    return ApplicationInfoResponse(
        name=settings.app_name,
        version=settings.app_version,
        api_version=settings.api_prefix.rsplit("/", 1)[-1],
    )


@router.get("/status", response_model=ConfigurationStatusResponse)
def configuration_status() -> ConfigurationStatusResponse:
    return ConfigurationStatusResponse(
        status="configured",
        name=settings.app_name,
        version=settings.app_version,
        api_version=settings.api_prefix.rsplit("/", 1)[-1],
        environment=settings.environment,
        log_level=settings.log_level,
        database_engine="sqlite",
        custom_database_url=settings.database_url is not None,
        cors_origin_count=len(settings.cors_origins),
    )

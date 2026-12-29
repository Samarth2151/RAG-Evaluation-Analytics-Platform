from typing import Literal

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    api_version: str
    database: Literal["connected", "disconnected"]
    ollama: Literal["available", "unavailable"]


class ReadinessResponse(BaseModel):
    status: Literal["ready", "not_ready"]
    api_version: str
    database: Literal["connected", "disconnected"]
    ollama: Literal["available", "unavailable"]


class ApplicationInfoResponse(BaseModel):
    name: str
    version: str
    api_version: str


class ConfigurationStatusResponse(BaseModel):
    status: Literal["configured"]
    name: str
    version: str
    api_version: str
    environment: Literal["development", "test", "production"]
    log_level: str
    database_engine: Literal["sqlite"]
    custom_database_url: bool
    cors_origin_count: int

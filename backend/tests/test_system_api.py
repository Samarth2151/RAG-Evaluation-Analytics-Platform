import logging
from typing import Annotated

import pytest
from fastapi import APIRouter, FastAPI, Query
from fastapi.testclient import TestClient
from pydantic import SecretStr, ValidationError

from app.core.config import Settings
from app.core.exceptions import register_exception_handlers


def test_readiness_reports_ready_and_database_status(
    document_client,
    monkeypatch,
) -> None:
    monkeypatch.setattr(
        "app.services.system.system_status_service.get_ollama_status",
        lambda: "available",
    )
    response = document_client.get("/api/v1/ready")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "api_version": "v1",
        "database": "connected",
        "ollama": "available",
    }


def test_readiness_returns_service_unavailable_when_database_is_down(
    document_client,
    monkeypatch,
) -> None:
    monkeypatch.setattr(
        "app.services.system.system_status_service.get_ollama_status",
        lambda: "unavailable",
    )
    monkeypatch.setattr(
        "app.services.system.check_database_connection",
        lambda: False,
    )

    response = document_client.get("/api/v1/ready")

    assert response.status_code == 503
    assert response.json() == {
        "status": "not_ready",
        "api_version": "v1",
        "database": "disconnected",
        "ollama": "unavailable",
    }


def test_application_info_and_configuration_status_do_not_expose_database_url(
    document_client,
    monkeypatch,
) -> None:
    monkeypatch.setattr(
        "app.core.config.settings.database_url",
        "sqlite:///private/path/should-not-be-returned.db",
    )
    info = document_client.get("/api/v1/info")
    configuration = document_client.get("/api/v1/status")

    assert info.status_code == 200
    assert info.json() == {
        "name": "RAG Evaluation & Analytics Platform",
        "version": "0.1.0",
        "api_version": "v1",
    }
    assert configuration.status_code == 200
    assert configuration.json()["custom_database_url"] is True
    assert "private" not in configuration.text
    assert "sqlite:///" not in configuration.text


def test_configuration_status_does_not_expose_gemini_api_key(
    document_client,
    monkeypatch,
) -> None:
    monkeypatch.setattr(
        "app.core.config.settings.gemini_api_key",
        SecretStr("sensitive-test-key"),
    )

    response = document_client.get("/api/v1/status")

    assert response.status_code == 200
    assert "sensitive-test-key" not in response.text


def test_missing_route_uses_consistent_error_response(document_client) -> None:
    response = document_client.get("/api/v1/not-a-route")

    assert response.status_code == 404
    assert response.json() == {
        "error": {
            "code": "http_404",
            "message": "The requested resource was not found.",
            "details": None,
        }
    }


def test_request_logging_includes_request_id_without_query_values(
    document_client,
    monkeypatch,
    caplog,
) -> None:
    monkeypatch.setattr(
        "app.services.system.system_status_service.get_ollama_status",
        lambda: "available",
    )
    caplog.set_level(logging.INFO, logger="app.requests")

    response = document_client.get("/api/v1/health?token=do-not-log")

    assert response.status_code == 200
    assert response.headers["x-request-id"]
    request_logs = [
        record
        for record in caplog.records
        if record.name == "app.requests"
    ]
    assert request_logs
    assert all("do-not-log" not in record.getMessage() for record in request_logs)
    assert request_logs[0].route == "/health"


def test_invalid_request_has_consistent_validation_error_response() -> None:
    validation_app = FastAPI()
    register_exception_handlers(validation_app)
    router = APIRouter()

    @router.get("/items")
    def get_items(limit: Annotated[int, Query(ge=1)]) -> dict[str, int]:
        return {"limit": limit}

    validation_app.include_router(router)
    with TestClient(validation_app) as client:
        response = client.get("/items?limit=0")

    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "validation_error"
    assert body["error"]["message"] == "Request validation failed."
    assert body["error"]["details"][0]["loc"] == ["query", "limit"]
    assert "input" not in body["error"]["details"][0]


def test_unhandled_exception_returns_safe_consistent_error_response() -> None:
    error_app = FastAPI()
    register_exception_handlers(error_app)
    router = APIRouter()

    @router.get("/failure")
    def fail() -> None:
        raise RuntimeError("sensitive exception content")

    error_app.include_router(router)
    with TestClient(error_app, raise_server_exceptions=False) as client:
        response = client.get("/failure")

    assert response.status_code == 500
    assert response.json() == {
        "error": {
            "code": "internal_server_error",
            "message": "An unexpected error occurred.",
        }
    }
    assert "sensitive exception content" not in response.text


def test_settings_reject_invalid_cors_origins_and_database_urls() -> None:
    with pytest.raises(ValidationError):
        Settings(cors_origins=["*"])

    with pytest.raises(ValidationError):
        Settings(cors_origins=["https://*.example.com"])

    with pytest.raises(ValidationError):
        Settings(cors_origins=["https://example.com:invalid"])

    with pytest.raises(ValidationError):
        Settings(database_url="postgresql://user:password@localhost/database")

    with pytest.raises(ValidationError):
        Settings(api_prefix="/api/../v1")


def test_settings_require_a_gemini_key_and_validate_ollama_url() -> None:
    with pytest.raises(ValidationError):
        Settings(llm_provider="gemini")

    configured = Settings(
        llm_provider="gemini",
        gemini_api_key="local-test-key",
    )
    assert configured.gemini_api_key is not None
    assert configured.gemini_api_key.get_secret_value() == "local-test-key"

    with pytest.raises(ValidationError):
        Settings(ollama_base_url="ftp://localhost:11434")

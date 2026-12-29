from dataclasses import dataclass
from typing import NoReturn

from app.core.config import settings
from app.services.models import ModelDiscoveryService


@dataclass
class FakeModel:
    model: str


@dataclass
class FakeResponse:
    models: list[FakeModel]


def test_discovery_combines_available_and_manually_configured_models(monkeypatch) -> None:
    monkeypatch.setattr(settings, "llm_provider", "ollama")
    monkeypatch.setattr(settings, "chat_model", "chat-local")
    monkeypatch.setattr(settings, "embedding_model", "embed-local")
    monkeypatch.setattr(settings, "evaluation_provider", "ollama")
    monkeypatch.setattr(settings, "evaluation_model", "judge-local")

    class FakeClient:
        def __init__(self, **kwargs) -> None:
            assert kwargs["host"] == settings.ollama_base_url

        def list(self) -> FakeResponse:
            return FakeResponse(models=[FakeModel(model="available-model:latest")])

    response = ModelDiscoveryService(client_factory=FakeClient).discover_ollama_models()
    models = {model.name: model for model in response.models}

    assert response.status == "available"
    assert models["available-model:latest"].available
    assert not models["chat-local"].available
    assert models["chat-local"].configured_for == ["chat"]
    assert models["embed-local"].configured_for == ["embedding"]
    assert models["judge-local"].configured_for == ["evaluation"]


def test_discovery_reports_provider_failure_without_returning_details() -> None:
    class UnavailableClient:
        def __init__(self, **kwargs) -> None:
            del kwargs

        def list(self) -> NoReturn:
            raise RuntimeError("secret service URL and token")

    response = ModelDiscoveryService(
        client_factory=UnavailableClient
    ).discover_ollama_models()

    assert response.status == "unavailable"
    assert response.models
    assert response.error_message is not None
    assert "secret service URL" not in response.error_message

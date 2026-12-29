import logging
from collections.abc import Callable, Sequence
from typing import Protocol

from ollama import Client

from app.core.config import settings
from app.schemas.models import AvailableModel, ModelDiscoveryResponse

logger = logging.getLogger(__name__)


class OllamaModel(Protocol):
    @property
    def model(self) -> str: ...


class OllamaModelList(Protocol):
    @property
    def models(self) -> Sequence[OllamaModel]: ...


class OllamaModelClient(Protocol):
    def list(self) -> OllamaModelList: ...


class ModelDiscoveryService:
    def __init__(
        self,
        client_factory: Callable[..., OllamaModelClient] = Client,
    ) -> None:
        self.client_factory = client_factory

    def discover_ollama_models(self) -> ModelDiscoveryResponse:
        try:
            response = self.client_factory(
                host=settings.ollama_base_url,
                timeout=settings.model_discovery_timeout_seconds,
            ).list()
            discovered = {
                item.model
                for item in response.models
                if isinstance(item.model, str) and item.model.strip()
            }
        except Exception as exc:
            logger.warning(
                "Ollama model discovery failed",
                extra={"exception_type": type(exc).__name__},
            )
            discovered = set()
            status = "unavailable"
            error_message = (
                "Ollama model discovery is unavailable. Check the Ollama service "
                "connection and try again."
            )
        else:
            status = "available"
            error_message = None

        configured: dict[str, set[str]] = {}

        def add_configured_model(name: str, purpose: str) -> None:
            configured.setdefault(name, set()).add(purpose)

        if settings.llm_provider == "ollama":
            add_configured_model(settings.chat_model, "chat")
        add_configured_model(settings.embedding_model, "embedding")
        if (settings.evaluation_provider or settings.llm_provider) == "ollama":
            add_configured_model(
                settings.evaluation_model or settings.chat_model,
                "evaluation",
            )
        names = sorted(discovered | configured.keys(), key=str.casefold)
        models = [
            AvailableModel(
                name=name,
                available=name in discovered,
                configured_for=[
                    purpose
                    for purpose in ("chat", "embedding", "evaluation")
                    if purpose in configured.get(name, set())
                ],
            )
            for name in names
        ]
        return ModelDiscoveryResponse(
            provider="ollama",
            status=status,
            models=models,
            error_message=error_message,
        )


model_discovery_service = ModelDiscoveryService()

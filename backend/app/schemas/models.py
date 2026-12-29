from typing import Literal

from pydantic import BaseModel


class AvailableModel(BaseModel):
    name: str
    available: bool
    configured_for: list[Literal["chat", "embedding", "evaluation"]]


class ModelDiscoveryResponse(BaseModel):
    provider: Literal["ollama"]
    status: Literal["available", "unavailable"]
    models: list[AvailableModel]
    error_message: str | None

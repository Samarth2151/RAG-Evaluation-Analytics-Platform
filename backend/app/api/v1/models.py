from fastapi import APIRouter

from app.schemas.models import ModelDiscoveryResponse
from app.services.models import model_discovery_service

router = APIRouter(prefix="/models")


@router.get("/ollama", response_model=ModelDiscoveryResponse)
def list_ollama_models() -> ModelDiscoveryResponse:
    return model_discovery_service.discover_ollama_models()

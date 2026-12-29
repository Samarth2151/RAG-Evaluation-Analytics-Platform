from typing import Literal

from app.repositories.database import check_database_connection

DatabaseStatus = Literal["connected", "disconnected"]
OllamaStatus = Literal["available", "unavailable"]


class SystemStatusService:
    def get_database_status(self) -> DatabaseStatus:
        return "connected" if check_database_connection() else "disconnected"

    def get_ollama_status(self) -> OllamaStatus:
        from app.services.models import model_discovery_service

        return model_discovery_service.discover_ollama_models().status


system_status_service = SystemStatusService()

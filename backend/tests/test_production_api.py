from uuid import uuid4

from app.database import session as database_session
from app.models.jobs import BackgroundJob
from app.schemas.models import AvailableModel, ModelDiscoveryResponse
from app.services.models import model_discovery_service


def test_model_discovery_api_returns_safe_model_metadata(
    document_client,
    monkeypatch,
) -> None:
    monkeypatch.setattr(
        model_discovery_service,
        "discover_ollama_models",
        lambda: ModelDiscoveryResponse(
            provider="ollama",
            status="available",
            models=[
                AvailableModel(
                    name="local-model",
                    available=True,
                    configured_for=["chat"],
                )
            ],
            error_message=None,
        ),
    )

    response = document_client.get("/api/v1/models/ollama")

    assert response.status_code == 200
    assert response.json() == {
        "provider": "ollama",
        "status": "available",
        "models": [
            {
                "name": "local-model",
                "available": True,
                "configured_for": ["chat"],
            }
        ],
        "error_message": None,
    }


def test_job_api_validates_input_and_paginates(document_client) -> None:
    response = document_client.post(
        "/api/v1/jobs/document-processing",
        json={"document_id": "not-a-uuid"},
    )
    assert response.status_code == 422

    with database_session.SessionLocal() as session:
        for _ in range(3):
            session.add(
                BackgroundJob(
                    id=str(uuid4()),
                    job_type="evaluation",
                    status="completed",
                    payload={},
                    progress=100,
                    message="Finished",
                )
            )
        session.commit()

    page = document_client.get("/api/v1/jobs?offset=1&limit=1")
    assert page.status_code == 200
    assert page.json()["total"] == 3
    assert len(page.json()["items"]) == 1
    assert page.json()["offset"] == 1

    invalid_page = document_client.get("/api/v1/jobs?limit=0")
    assert invalid_page.status_code == 422


def test_nonexistent_document_job_returns_not_found(document_client) -> None:
    response = document_client.post(
        "/api/v1/jobs/document-processing",
        json={"document_id": str(uuid4())},
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "document_not_found"

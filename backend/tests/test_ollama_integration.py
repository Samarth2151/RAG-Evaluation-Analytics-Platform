import json
from urllib.error import URLError
from urllib.request import Request, urlopen

import pytest

from app.core.config import settings


def _required_ollama_models_available() -> bool:
    request = Request(f"{settings.ollama_base_url}/api/tags")
    try:
        with urlopen(request, timeout=2) as response:
            models = json.loads(response.read()).get("models", [])
    except (OSError, URLError, ValueError):
        return False
    available = {model.get("name", "").split(":", 1)[0] for model in models}
    return {"llama3.2", "nomic-embed-text"}.issubset(available)


@pytest.mark.skipif(
    not _required_ollama_models_available(),
    reason="Ollama and the default chat/embedding models are not available.",
)
def test_live_ollama_document_index_retrieval_and_chat(ollama_client) -> None:
    uploaded = ollama_client.post(
        "/api/v1/documents/upload",
        files={
            "file": (
                "ollama-live.txt",
                b"The project launch code is Cedar-418.",
                "text/plain",
            )
        },
    )
    assert uploaded.status_code == 201
    document_id = uploaded.json()["id"]
    try:
        processed = ollama_client.post(
            f"/api/v1/documents/{document_id}/process"
        )
        assert processed.status_code == 200
        assert processed.json()["status"] == "processed"
        assert processed.json()["indexing_status"] == "indexed"

        response = ollama_client.post(
            "/api/v1/chat/query",
            json={
                "question": "What is the project launch code?",
                "document_ids": [document_id],
            },
        )
        assert response.status_code == 200
        body = response.json()
        assert body["answer"]
        assert body["provider"] == "ollama"
        assert body["model"] == "llama3.2"
        assert body["sources"]
        assert body["sources"][0]["document_id"] == document_id
        assert body["retrieved_chunks"][0]["content"] == (
            "The project launch code is Cedar-418."
        )
    finally:
        ollama_client.delete(f"/api/v1/documents/{document_id}")

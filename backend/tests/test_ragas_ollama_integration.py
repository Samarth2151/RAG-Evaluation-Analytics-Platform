import json
from urllib.error import URLError
from urllib.request import Request, urlopen

import pytest

from app.core.config import settings


def _ollama_models_available() -> bool:
    request = Request(f"{settings.ollama_base_url}/api/tags")
    try:
        with urlopen(request, timeout=2) as response:
            models = json.loads(response.read()).get("models", [])
    except (OSError, URLError, ValueError):
        return False
    available = {model.get("name", "").split(":", 1)[0] for model in models}
    return {"llama3.2", "nomic-embed-text"}.issubset(available)


@pytest.mark.skipif(
    not _ollama_models_available(),
    reason="Ollama and its default chat/embedding models are not available.",
)
def test_live_ragas_evaluation_with_ollama(
    ollama_client,
    monkeypatch,
) -> None:
    monkeypatch.setattr(settings, "evaluation_provider", "ollama")
    monkeypatch.setattr(settings, "evaluation_model", "llama3.2")

    uploaded = ollama_client.post(
        "/api/v1/documents/upload",
        files={
            "file": (
                "evaluation-live.txt",
                b"The research archive opened in 2018 and serves the Northwind team.",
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

        dataset = ollama_client.post(
            "/api/v1/datasets",
            json={"name": "Live RAGAS check"},
        )
        assert dataset.status_code == 201
        dataset_id = dataset.json()["id"]
        sample = ollama_client.post(
            f"/api/v1/datasets/{dataset_id}/samples",
            json={
                "question": "When did the research archive open?",
                "ground_truth": "The research archive opened in 2018.",
                "expected_context": [
                    "The research archive opened in 2018 and serves the Northwind team."
                ],
            },
        )
        assert sample.status_code == 201

        response = ollama_client.post(
            "/api/v1/evaluations/run",
            json={"dataset_id": dataset_id},
        )
        assert response.status_code == 201
        evaluation = response.json()
        results = ollama_client.get(
            f"/api/v1/evaluations/{evaluation['id']}/results"
        ).json()["items"]
        assert evaluation["status"] == "completed", (
            f"evaluation={evaluation}, results={results}"
        )
        assert len(results) == 1
        for metric in (
            "faithfulness_score",
            "answer_relevancy_score",
            "context_precision_score",
            "context_recall_score",
        ):
            assert results[0][metric] is not None
            assert 0.0 <= results[0][metric] <= 1.0
    finally:
        ollama_client.delete(f"/api/v1/documents/{document_id}")

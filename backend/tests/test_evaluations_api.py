import asyncio
import csv
import io
from uuid import uuid4

import pytest

from app.core.config import settings
from app.services.advanced.reports import ReportService
from app.services.evaluations.runner import evaluation_service
from app.services.rag.pipeline import RAGResult
from app.services.rag.retrieval import RetrievedChunk


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("=SUM(A1:A2)", "'=SUM(A1:A2)"),
        ("  +cmd", "'  +cmd"),
        ("\t-1+2", "'\t-1+2"),
        ("\r@SUM(A1)", "'\r@SUM(A1)"),
        ("ordinary text", "ordinary text"),
        ("", ""),
    ],
)
def test_csv_export_neutralizes_spreadsheet_formulas(
    value: str,
    expected: str,
) -> None:
    row = next(csv.reader(io.StringIO(ReportService._csv_line([value]))))

    assert row == [expected]


def _create_dataset(client, *, name: str = "quality checks") -> str:
    response = client.post(
        "/api/v1/datasets",
        json={"name": name, "description": "Evaluation samples"},
    )
    assert response.status_code == 201
    return response.json()["id"]


def _add_sample(
    client,
    dataset_id: str,
    *,
    question: str = "What is the project code?",
    ground_truth: str | None = "Cedar-418",
    **values,
) -> dict:
    payload = {
        "question": question,
        "ground_truth": ground_truth,
        **values,
    }
    response = client.post(
        f"/api/v1/datasets/{dataset_id}/samples",
        json=payload,
    )
    assert response.status_code == 201
    return response.json()["items"][0]


def test_dataset_and_sample_crud(evaluation_client) -> None:
    dataset_id = _create_dataset(evaluation_client)
    created = _add_sample(
        evaluation_client,
        dataset_id,
        expected_context=["The code is Cedar-418."],
        metadata={"source": "manual", "nested": {"verified": True}},
    )

    listed = evaluation_client.get(f"/api/v1/datasets/{dataset_id}")
    assert listed.status_code == 200
    assert listed.json()["sample_count"] == 1
    assert created["metadata"]["source"] == "manual"
    assert created["expected_context"] == ["The code is Cedar-418."]

    updated_dataset = evaluation_client.put(
        f"/api/v1/datasets/{dataset_id}",
        json={"description": "Updated description"},
    )
    assert updated_dataset.json()["description"] == "Updated description"
    assert updated_dataset.json()["sample_count"] == 1

    updated_sample = evaluation_client.put(
        f"/api/v1/datasets/{dataset_id}/samples/{created['id']}",
        json={"question": "What is the updated project code?", "metadata": None},
    )
    assert updated_sample.status_code == 200
    assert updated_sample.json()["question"] == "What is the updated project code?"
    assert updated_sample.json()["metadata"] == {}

    listed_samples = evaluation_client.get(
        f"/api/v1/datasets/{dataset_id}/samples"
    )
    assert listed_samples.json()["total"] == 1
    assert listed_samples.json()["items"][0]["ground_truth"] == "Cedar-418"

    deleted_sample = evaluation_client.delete(
        f"/api/v1/datasets/{dataset_id}/samples/{created['id']}"
    )
    assert deleted_sample.status_code == 204
    assert evaluation_client.get(
        f"/api/v1/datasets/{dataset_id}/samples"
    ).json()["total"] == 0
    assert evaluation_client.delete(
        f"/api/v1/datasets/{dataset_id}"
    ).status_code == 204


def test_add_sample_batch(evaluation_client) -> None:
    dataset_id = _create_dataset(evaluation_client)
    response = evaluation_client.post(
        f"/api/v1/datasets/{dataset_id}/samples",
        json={
            "samples": [
                {"question": "Question one?", "ground_truth": "Answer one."},
                {"question": "Question two?", "ground_truth": "Answer two."},
            ]
        },
    )

    assert response.status_code == 201
    assert response.json()["total"] == 2
    assert [item["question"] for item in response.json()["items"]] == [
        "Question one?",
        "Question two?",
    ]


def test_dataset_csv_and_json_import_validation(evaluation_client) -> None:
    dataset_id = _create_dataset(evaluation_client)
    csv_content = (
        "question,ground_truth,expected_context,metadata\r\n"
        '"Where is the launch code?","Cedar-418",'
        '"[""The launch code is Cedar-418.""]","{""source"":""csv""}"\r\n'
    )
    imported_csv = evaluation_client.post(
        f"/api/v1/datasets/{dataset_id}/import",
        files={"file": ("samples.csv", csv_content.encode("utf-8"), "text/csv")},
    )
    assert imported_csv.status_code == 201
    assert imported_csv.json()["items"][0]["metadata"] == {"source": "csv"}
    assert imported_csv.json()["items"][0]["expected_context"] == [
        "The launch code is Cedar-418."
    ]

    json_content = (
        '[{"question":"Who maintains the service?",'
        '"ground_truth":"The platform team.",'
        '"metadata":{"source":"json"}}]'
    )
    imported_json = evaluation_client.post(
        f"/api/v1/datasets/{dataset_id}/import",
        files={"file": ("samples.json", json_content.encode("utf-8"), "application/json")},
    )
    assert imported_json.status_code == 201
    assert imported_json.json()["items"][0]["metadata"] == {"source": "json"}

    malformed = evaluation_client.post(
        f"/api/v1/datasets/{dataset_id}/import",
        files={"file": ("samples.json", b"{bad", "application/json")},
    )
    assert malformed.status_code == 422
    assert malformed.json()["error"]["code"] == "invalid_evaluation_dataset"
    unsupported = evaluation_client.post(
        f"/api/v1/datasets/{dataset_id}/import",
        files={"file": ("samples.txt", b"question", "text/plain")},
    )
    assert unsupported.status_code == 422


def test_dataset_import_limits_and_invalid_rows(
    evaluation_client,
    monkeypatch,
) -> None:
    dataset_id = _create_dataset(evaluation_client)
    monkeypatch.setattr(settings, "evaluation_import_max_size_mb", 1)

    invalid_row = evaluation_client.post(
        f"/api/v1/datasets/{dataset_id}/import",
        files={
            "file": (
                "invalid.json",
                b'[{"question":" "}]',
                "application/json",
            )
        },
    )
    assert invalid_row.status_code == 422
    assert "row 1" in invalid_row.json()["error"]["message"]

    monkeypatch.setattr(settings, "evaluation_import_max_size_mb", 1)
    too_large = evaluation_client.post(
        f"/api/v1/datasets/{dataset_id}/import",
        files={
            "file": (
                "large.json",
                b" " * (1024 * 1024 + 1),
                "application/json",
            )
        },
    )
    assert too_large.status_code == 413


def test_evaluation_persists_metric_results_and_aggregates(evaluation_client) -> None:
    dataset_id = _create_dataset(evaluation_client)
    _add_sample(evaluation_client, dataset_id)
    _add_sample(
        evaluation_client,
        dataset_id,
        question="Which identifier is used?",
        ground_truth="Cedar-418",
    )

    request = evaluation_client.post(
        "/api/v1/evaluations/run",
        json={"dataset_id": dataset_id},
    )

    assert request.status_code == 201
    run = request.json()
    assert run["status"] == "completed"
    assert run["total_samples"] == 2
    assert run["completed_samples"] == 2
    assert run["failed_samples"] == 0
    assert run["evaluator_provider"] == settings.llm_provider
    assert run["evaluator_model"] == (
        settings.evaluation_model or settings.chat_model
    )

    persisted = evaluation_client.get(
        f"/api/v1/evaluations/{run['id']}/results"
    )
    assert persisted.status_code == 200
    assert persisted.json()["total"] == 2
    result = next(
        item
        for item in persisted.json()["items"]
        if item["question"] == "What is the project code?"
    )
    assert result["generated_answer"] == "Answer for What is the project code?."
    assert result["reference_answer"] == "Cedar-418"
    assert result["retrieved_contexts"] == ["The project code is Cedar-418."]
    assert result["faithfulness_score"] == 0.8
    assert result["answer_relevancy_score"] == 0.6
    assert result["context_precision_score"] == 0.4
    assert result["context_recall_score"] == 0.2

    summary = evaluation_client.get(
        f"/api/v1/evaluations/{run['id']}/summary"
    )
    assert summary.status_code == 200
    assert summary.json()["average_faithfulness"] == 0.9
    assert summary.json()["average_answer_relevancy"] == 0.7
    assert summary.json()["average_context_precision"] == 0.5
    assert summary.json()["average_context_recall"] == pytest.approx(0.3)
    assert summary.json()["average_execution_time"] == pytest.approx(
        sum(item["execution_time"] for item in persisted.json()["items"]) / 2
    )

    assert evaluation_client.delete(
        f"/api/v1/datasets/{dataset_id}"
    ).status_code == 409
    assert evaluation_client.get("/api/v1/evaluations").json()["total"] == 1


def test_missing_references_and_contexts_are_not_given_fake_scores(
    evaluation_client,
) -> None:
    dataset_id = _create_dataset(evaluation_client)
    _add_sample(
        evaluation_client,
        dataset_id,
        ground_truth=None,
        expected_context=["The expected context is preserved but not a reference answer."],
    )
    no_context_dataset = _create_dataset(
        evaluation_client,
        name="no retrieved context",
    )
    _add_sample(
        evaluation_client,
        no_context_dataset,
        question="Why is there no source?",
        ground_truth="A known answer",
    )

    run = evaluation_client.post(
        "/api/v1/evaluations/run",
        json={"dataset_id": dataset_id},
    ).json()
    result = evaluation_client.get(
        f"/api/v1/evaluations/{run['id']}/results"
    ).json()["items"][0]
    assert result["reference_answer"] is None
    assert result["faithfulness_score"] == 0.8
    assert result["answer_relevancy_score"] == 0.6
    assert result["context_precision_score"] is None
    assert result["context_recall_score"] is None
    assert result["status"] == "partial"

    no_context_run = evaluation_client.post(
        "/api/v1/evaluations/run",
        json={
            "dataset_id": no_context_dataset,
            "metrics": ["faithfulness", "answer_relevancy"],
        },
    ).json()
    no_context_result = evaluation_client.get(
        f"/api/v1/evaluations/{no_context_run['id']}/results"
    ).json()["items"][0]
    assert no_context_result["retrieved_contexts"] == []
    assert no_context_result["faithfulness_score"] is None
    assert no_context_result["answer_relevancy_score"] == 0.6
    assert no_context_result["status"] == "partial"


def test_partial_metric_failure_is_recorded_without_provider_details(
    evaluation_client,
    monkeypatch,
) -> None:
    monkeypatch.setattr(
        evaluation_service,
        "scorer_factory",
        _partial_failure_scorer_factory,
    )
    dataset_id = _create_dataset(evaluation_client)
    _add_sample(evaluation_client, dataset_id)

    run = evaluation_client.post(
        "/api/v1/evaluations/run",
        json={"dataset_id": dataset_id},
    ).json()
    result = evaluation_client.get(
        f"/api/v1/evaluations/{run['id']}/results"
    ).json()["items"][0]
    assert run["status"] == "partial"
    assert result["status"] == "partial"
    assert result["context_recall_score"] is None
    assert "could not be scored" in result["error_message"]
    assert "private provider detail" not in result["error_message"]


def test_custom_evaluation_metrics_are_scored_and_missing_references_stay_null(
    evaluation_client,
) -> None:
    dataset_id = _create_dataset(evaluation_client, name="custom metric checks")
    _add_sample(
        evaluation_client,
        dataset_id,
        expected_context=["The project code is Cedar-418."],
    )
    run = evaluation_client.post(
        "/api/v1/evaluations/run",
        json={
            "dataset_id": dataset_id,
            "metrics": [
                "context_relevance",
                "citation_accuracy",
                "retrieval_hit_rate",
                "retrieval_mrr",
            ],
        },
    ).json()
    result = evaluation_client.get(
        f"/api/v1/evaluations/{run['id']}/results"
    ).json()["items"][0]

    assert result["custom_metrics"] == {
        "context_relevance": 1.0,
        "citation_accuracy": 0.0,
        "retrieval_hit_rate": 1.0,
        "retrieval_mrr": 1.0,
    }

    summary = evaluation_client.get(
        f"/api/v1/evaluations/{run['id']}/summary"
    ).json()
    assert summary["average_custom_metrics"]["retrieval_mrr"] == 1.0


def test_reference_dependent_metrics_remain_unavailable_without_ground_truth(
    evaluation_client,
) -> None:
    dataset_id = _create_dataset(evaluation_client, name="missing reference")
    _add_sample(
        evaluation_client,
        dataset_id,
        ground_truth=None,
        expected_context=None,
    )
    run = evaluation_client.post(
        "/api/v1/evaluations/run",
        json={
            "dataset_id": dataset_id,
            "metrics": ["answer_correctness", "retrieval_hit_rate", "retrieval_mrr"],
        },
    ).json()
    result = evaluation_client.get(
        f"/api/v1/evaluations/{run['id']}/results"
    ).json()["items"][0]

    assert result["answer_correctness_score"] is None
    assert result["custom_metrics"] == {}
    assert result["status"] == "failed"


def test_evaluation_validation_empty_dataset_and_provider_failure(
    evaluation_client,
    monkeypatch,
) -> None:
    dataset_id = _create_dataset(evaluation_client)
    empty = evaluation_client.post(
        "/api/v1/evaluations/run",
        json={"dataset_id": dataset_id},
    )
    assert empty.status_code == 422
    assert empty.json()["error"]["code"] == "empty_evaluation_dataset"

    invalid_metrics = evaluation_client.post(
        "/api/v1/evaluations/run",
        json={"dataset_id": dataset_id, "metrics": ["unsupported"]},
    )
    assert invalid_metrics.status_code == 422

    _add_sample(evaluation_client, dataset_id)

    def fail_scorer_factory(provider, model):
        del provider, model
        raise RuntimeError("private provider detail")

    monkeypatch.setattr(
        evaluation_service,
        "scorer_factory",
        fail_scorer_factory,
    )
    unavailable = evaluation_client.post(
        "/api/v1/evaluations/run",
        json={"dataset_id": dataset_id},
    )
    assert unavailable.status_code == 201
    assert unavailable.json()["status"] == "failed"
    assert "private provider detail" not in unavailable.text
    stored_run = evaluation_client.get("/api/v1/evaluations")
    assert stored_run.json()["items"][0]["status"] == "failed"
    stored_result = evaluation_client.get(
        f"/api/v1/evaluations/{stored_run.json()['items'][0]['id']}/results"
    )
    assert stored_result.json()["total"] == 1
    assert stored_result.json()["items"][0]["status"] == "failed"
    assert stored_result.json()["items"][0]["generated_answer"]


def test_failed_rag_sample_is_persisted_and_score_values_are_bounded(
    evaluation_client,
    monkeypatch,
) -> None:
    monkeypatch.setattr(
        evaluation_service,
        "scorer_factory",
        _out_of_range_scorer_factory,
    )
    dataset_id = _create_dataset(evaluation_client)
    _add_sample(evaluation_client, dataset_id)
    original_query = evaluation_service.pipeline.query

    def fail_generation(session, question, **kwargs):
        del session, question, kwargs
        raise RuntimeError("private RAG provider details")

    monkeypatch.setattr(evaluation_service.pipeline, "query", fail_generation)
    run = evaluation_client.post(
        "/api/v1/evaluations/run",
        json={"dataset_id": dataset_id},
    ).json()
    result = evaluation_client.get(
        f"/api/v1/evaluations/{run['id']}/results"
    ).json()["items"][0]
    assert run["status"] == "failed"
    assert result["status"] == "failed"
    assert result["generated_answer"] is None
    assert "private RAG provider details" not in result["error_message"]
    assert evaluation_client.get(
        f"/api/v1/evaluations/{run['id']}/summary"
    ).json()["average_faithfulness"] is None

    monkeypatch.setattr(evaluation_service.pipeline, "query", original_query)
    second_dataset = _create_dataset(evaluation_client, name="bounded scores")
    _add_sample(evaluation_client, second_dataset)
    bounded = evaluation_client.post(
        "/api/v1/evaluations/run",
        json={"dataset_id": second_dataset},
    ).json()
    bounded_result = evaluation_client.get(
        f"/api/v1/evaluations/{bounded['id']}/results"
    ).json()["items"][0]
    assert bounded_result["faithfulness_score"] == 1.0
    assert bounded_result["answer_relevancy_score"] == 0.0


def test_evaluation_metric_timeout_is_persisted(
    evaluation_client,
    monkeypatch,
) -> None:
    monkeypatch.setattr(settings, "evaluation_timeout_seconds", 0.01)

    monkeypatch.setattr(
        evaluation_service,
        "scorer_factory",
        _create_slow_scorer,
    )
    dataset_id = _create_dataset(evaluation_client)
    _add_sample(evaluation_client, dataset_id)
    run = evaluation_client.post(
        "/api/v1/evaluations/run",
        json={"dataset_id": dataset_id, "metrics": ["answer_relevancy"]},
    ).json()
    result = evaluation_client.get(
        f"/api/v1/evaluations/{run['id']}/results"
    ).json()["items"][0]

    assert run["status"] == "failed"
    assert result["answer_relevancy_score"] is None
    assert "timed out" in result["error_message"]


class _FakeScorer:
    def __init__(
        self,
        *,
        scores: dict[str, float] | None = None,
        failure: tuple[str, str] | None = None,
    ) -> None:
        self.scores = scores or {
            "faithfulness": 0.8,
            "answer_relevancy": 0.6,
            "context_precision": 0.4,
            "context_recall": 0.2,
        }
        self.failure = failure

    async def score(self, metric_name, sample) -> float:
        assert sample.user_input
        assert sample.response
        if self.failure and metric_name == self.failure[0]:
            raise RuntimeError(self.failure[1])
        score = self.scores[metric_name]
        return (
            min(1.0, score + 0.2)
            if sample.user_input.startswith("Which")
            else score
        )

    async def close(self) -> None:
        return None


def _partial_failure_scorer_factory(provider, model):
    del provider, model
    return _FakeScorer(failure=("context_recall", "private provider detail"))


def _out_of_range_scorer_factory(provider, model):
    del provider, model
    return _FakeScorer(
        scores={
            "faithfulness": 1.2,
            "answer_relevancy": -0.3,
            "context_precision": 0.4,
            "context_recall": 0.2,
        }
    )


def _create_slow_scorer(provider, model):
    del provider, model
    return _SlowScorer()


class _SlowScorer(_FakeScorer):
    async def score(self, metric_name, sample) -> float:
        await asyncio.sleep(0.05)
        return await super().score(metric_name, sample)


@pytest.fixture
def evaluation_client(rag_client, monkeypatch):
    def fake_query(_session, question, **_kwargs):
        del _session, _kwargs
        if question == "What is the project code?" or question.startswith("Which"):
            chunks = [
                RetrievedChunk(
                    chunk_id=str(uuid4()),
                    document_id=str(uuid4()),
                    filename="source.txt",
                    page_number=None,
                    content="The project code is Cedar-418.",
                    similarity=0.95,
                )
            ]
        else:
            chunks = []
        answer = (
            f"Answer for {question}."
            if chunks
            else "I couldn't find relevant information in the indexed documents."
        )
        return RAGResult(
            answer=answer,
            retrieved_chunks=chunks,
            model=settings.chat_model,
            provider=settings.llm_provider,
            response_time=0.01,
        )

    monkeypatch.setattr(evaluation_service.pipeline, "query", fake_query)
    monkeypatch.setattr(
        evaluation_service,
        "scorer_factory",
        _default_scorer_factory,
    )
    return rag_client


def _default_scorer_factory(provider, model):
    del provider, model
    return _FakeScorer()


def test_model_comparison_persists_provider_specific_runs_and_exports(
    evaluation_client,
) -> None:
    dataset_id = _create_dataset(evaluation_client, name="comparison data")
    _add_sample(evaluation_client, dataset_id)

    response = evaluation_client.post(
        "/api/v1/comparisons/run",
        json={
            "dataset_id": dataset_id,
            "models": [
                {"provider": "ollama", "model_name": "answer-a"},
                {"provider": "gemini", "model_name": "answer-b"},
            ],
            "configuration": {"metrics": ["faithfulness"]},
        },
    )

    assert response.status_code == 201
    comparison = response.json()
    assert comparison["status"] == "completed"
    assert [
        (result["model_provider"], result["model_name"])
        for result in comparison["results"]
    ] == [("ollama", "answer-a"), ("gemini", "answer-b")]
    assert all(
        result["summary"]["average_faithfulness"] == pytest.approx(0.8)
        for result in comparison["results"]
    )

    evaluation_id = comparison["results"][0]["evaluation_run_id"]
    csv_response = evaluation_client.get(
        f"/api/v1/reports/evaluations/{evaluation_id}/csv"
    )
    assert csv_response.status_code == 200
    assert csv_response.headers["content-type"].startswith("text/csv")
    assert "attachment;" in csv_response.headers["content-disposition"]
    assert "What is the project code?" in csv_response.text

    json_response = evaluation_client.get(
        f"/api/v1/reports/comparisons/{comparison['id']}/json"
    )
    assert json_response.status_code == 200
    exported = json_response.json()
    assert exported["comparison"]["id"] == comparison["id"]
    assert len(exported["models"]) == 2
    assert exported["models"][0]["sample_results"][0]["faithfulness_score"] == 0.8
    assert "GEMINI_API_KEY" not in json_response.text

    pdf_response = evaluation_client.get(
        f"/api/v1/reports/comparisons/{comparison['id']}/pdf"
    )
    assert pdf_response.status_code == 200
    assert pdf_response.headers["content-type"].startswith("application/pdf")
    assert pdf_response.content.startswith(b"%PDF-")


def test_experiment_lifecycle_cancellation_and_duplicate_execution(
    evaluation_client,
) -> None:
    dataset_id = _create_dataset(evaluation_client, name="experiment data")
    _add_sample(evaluation_client, dataset_id)
    payload = {
        "name": "Answer model sweep",
        "description": "Same data and judge across both models.",
        "dataset_id": dataset_id,
        "models": [
            {"provider": "ollama", "model_name": "answer-a"},
            {"provider": "ollama", "model_name": "answer-b"},
        ],
        "configuration": {"metrics": ["answer_relevancy"]},
    }
    created = evaluation_client.post("/api/v1/experiments", json=payload)
    assert created.status_code == 201
    experiment_id = created.json()["id"]
    assert created.json()["status"] == "created"

    cancelled = evaluation_client.post(
        f"/api/v1/experiments/{experiment_id}/cancel"
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"
    assert evaluation_client.post(
        f"/api/v1/experiments/{experiment_id}/run"
    ).status_code == 409
    assert evaluation_client.delete(
        f"/api/v1/experiments/{experiment_id}"
    ).status_code == 204

    created = evaluation_client.post("/api/v1/experiments", json=payload)
    experiment_id = created.json()["id"]
    executed = evaluation_client.post(
        f"/api/v1/experiments/{experiment_id}/run"
    )
    assert executed.status_code == 200
    assert executed.json()["status"] == "completed"
    assert len(executed.json()["results"]) == 2
    assert executed.json()["results"][0]["summary"]["average_answer_relevancy"] == 0.6

    duplicate = evaluation_client.post(
        f"/api/v1/experiments/{experiment_id}/run"
    )
    assert duplicate.status_code == 409
    assert evaluation_client.get(
        f"/api/v1/experiments/{experiment_id}/results"
    ).json()[0]["evaluation_run_id"]

    export = evaluation_client.get(
        f"/api/v1/reports/experiments/{experiment_id}/csv"
    )
    assert export.status_code == 200
    assert "answer-a" in export.text
    assert evaluation_client.delete(
        f"/api/v1/experiments/{experiment_id}"
    ).status_code == 204


def test_analytics_aggregate_only_persisted_runs_and_performance(
    evaluation_client,
) -> None:
    dataset_id = _create_dataset(evaluation_client, name="analytics data")
    _add_sample(evaluation_client, dataset_id)
    run = evaluation_client.post(
        "/api/v1/evaluations/run",
        json={"dataset_id": dataset_id, "metrics": ["faithfulness"]},
    ).json()

    overview = evaluation_client.get("/api/v1/analytics/overview").json()
    assert overview["total_evaluation_runs"] == 1
    assert overview["average_faithfulness"] == pytest.approx(0.8)
    assert overview["completed_samples"] == 1

    trends = evaluation_client.get("/api/v1/analytics/trends").json()
    assert trends["total"] == 1
    assert trends["items"][0]["evaluation_id"] == run["id"]
    assert trends["items"][0]["average_faithfulness"] == pytest.approx(0.8)

    models = evaluation_client.get("/api/v1/analytics/models").json()
    assert models["total"] == 1
    assert models["items"][0]["model_name"] == settings.chat_model
    assert models["items"][0]["average_response_seconds"] is None

    datasets = evaluation_client.get("/api/v1/analytics/datasets").json()
    assert datasets["items"][0]["dataset_name"] == "analytics data"
    assert datasets["items"][0]["average_faithfulness"] == pytest.approx(0.8)

    performance = evaluation_client.get("/api/v1/analytics/performance").json()
    assert performance["request_count"] == 1
    assert performance["average_total_seconds"] > 0
    assert performance["average_generation_seconds"] is None
    assert performance["average_input_tokens"] is None

    invalid_range = evaluation_client.get(
        "/api/v1/analytics/trends?start_date=2026-02-02&end_date=2026-02-01"
    )
    assert invalid_range.status_code == 422


def test_structured_output_failure_is_retried_and_kept_metric_specific(
    evaluation_client,
    monkeypatch,
) -> None:
    from instructor.core import InstructorRetryException

    monkeypatch.setattr(settings, "evaluation_metric_retries", 1)
    monkeypatch.setattr(settings, "evaluation_metric_retry_delay_seconds", 0)

    class RetryOnceScorer(_FakeScorer):
        def __init__(self) -> None:
            super().__init__()
            self.calls = 0

        async def score(self, metric_name, sample) -> float:
            self.calls += 1
            if self.calls == 1:
                raise InstructorRetryException(
                    "structured response was invalid",
                    n_attempts=1,
                    total_usage=None,
                )
            return await super().score(metric_name, sample)

    scorer = RetryOnceScorer()
    monkeypatch.setattr(
        evaluation_service,
        "scorer_factory",
        lambda _provider, _model: scorer,
    )
    dataset_id = _create_dataset(evaluation_client, name="retry data")
    _add_sample(evaluation_client, dataset_id)

    response = evaluation_client.post(
        "/api/v1/evaluations/run",
        json={"dataset_id": dataset_id, "metrics": ["faithfulness"]},
    )
    assert response.status_code == 201
    assert response.json()["status"] == "completed"
    assert scorer.calls == 2
    result = evaluation_client.get(
        f"/api/v1/evaluations/{response.json()['id']}/results"
    ).json()["items"][0]
    assert result["faithfulness_score"] == pytest.approx(0.8)

    class AlwaysInvalidScorer(_FakeScorer):
        async def score(self, metric_name, sample) -> float:
            raise InstructorRetryException(
                "structured response stayed invalid",
                n_attempts=1,
                total_usage=None,
            )

    monkeypatch.setattr(
        evaluation_service,
        "scorer_factory",
        lambda _provider, _model: AlwaysInvalidScorer(),
    )
    failed = evaluation_client.post(
        "/api/v1/evaluations/run",
        json={"dataset_id": dataset_id, "metrics": ["faithfulness"]},
    )
    failed_result = evaluation_client.get(
        f"/api/v1/evaluations/{failed.json()['id']}/results"
    ).json()["items"][0]
    assert failed.json()["status"] == "failed"
    assert failed_result["faithfulness_score"] is None
    assert "failed after 2 attempts" in failed_result["error_message"]

from unittest.mock import Mock

from app.core.config import settings
from app.database import session as database_session
from app.models.document import Document
from app.services.rag.embeddings import embedding_service
from app.services.rag.errors import ProviderUnavailableError
from app.services.rag.indexing import document_indexing_service
from app.services.rag.llm import LLMGeneration, llm_service
from app.services.rag.vector_store import vector_store


def _upload(client, filename: str, content: bytes):
    return client.post(
        "/api/v1/documents/upload",
        files={"file": (filename, content, "text/plain")},
    )


def test_document_processing_indexes_chunks_chat_returns_citations_and_deletes_vectors(
    rag_client,
    monkeypatch,
) -> None:
    llm_calls: list[str] = []

    def generate(question, sources, *, model=None, provider=None):
        del provider
        llm_calls.append(question)
        assert sources
        assert model is None
        return LLMGeneration(
            answer="The source contains a supported fact [1].",
            input_tokens=None,
            output_tokens=None,
        )

    monkeypatch.setattr(llm_service, "generate_with_usage", generate)
    uploaded = _upload(rag_client, "notes.txt", b"A supported fact from a source.")
    document_id = uploaded.json()["id"]

    processed = rag_client.post(f"/api/v1/documents/{document_id}/process")
    index_status = rag_client.get(f"/api/v1/documents/{document_id}/index")

    assert processed.json()["status"] == "processed"
    assert processed.json()["indexing_status"] == "indexed"
    assert index_status.json()["status"] == "indexed"
    assert index_status.json()["indexed_chunk_count"] == 1

    chat = rag_client.post(
        "/api/v1/chat/query",
        json={"question": "What fact is in the source?", "document_ids": [document_id]},
    )
    assert chat.status_code == 200
    body = chat.json()
    assert body["answer"] == "The source contains a supported fact [1]."
    assert body["provider"] == settings.llm_provider
    assert body["model"] == settings.chat_model
    assert body["sources"][0]["document_id"] == document_id
    assert body["sources"][0]["filename"] == "notes.txt"
    assert body["sources"][0]["chunk_id"] == body["retrieved_chunks"][0]["chunk_id"]
    assert body["retrieved_chunks"][0]["content"] == "A supported fact from a source."
    assert llm_calls == ["What fact is in the source?"]

    chunk_id = body["retrieved_chunks"][0]["chunk_id"]
    collection_name = vector_store.collection_name_for_model(
        embedding_service.model_name,
        embedding_service.dimensions,
    )
    assert vector_store.get_existing_ids(collection_name, [chunk_id]) == {chunk_id}
    deleted = rag_client.delete(f"/api/v1/documents/{document_id}")
    assert deleted.status_code == 204
    assert vector_store.get_existing_ids(collection_name, [chunk_id]) == set()


def test_chat_without_context_does_not_call_the_llm(rag_client, monkeypatch) -> None:
    monkeypatch.setattr(
        llm_service,
        "generate_with_usage",
        Mock(side_effect=AssertionError("LLM was called")),
    )

    response = rag_client.post(
        "/api/v1/chat/query",
        json={"question": "Question with no indexed source"},
    )

    assert response.status_code == 200
    assert response.json()["sources"] == []
    assert response.json()["retrieved_chunks"] == []
    assert "couldn't find relevant information" in response.json()["answer"]


def test_chat_validation_and_similarity_filter(rag_client, monkeypatch) -> None:
    monkeypatch.setattr(
        embedding_service,
        "embed_query",
        Mock(return_value=[0.0, 1.0, 0.0]),
    )
    monkeypatch.setattr(
        llm_service,
        "generate_with_usage",
        Mock(
            return_value=LLMGeneration(
                answer="Answer [1].",
                input_tokens=None,
                output_tokens=None,
            )
        ),
    )
    uploaded = _upload(rag_client, "filtered.txt", b"Filtered source text.")
    document_id = uploaded.json()["id"]
    rag_client.post(f"/api/v1/documents/{document_id}/process")

    invalid = rag_client.post(
        "/api/v1/chat/query",
        json={"question": "valid", "top_k": 0},
    )
    filtered = rag_client.post(
        "/api/v1/chat/query",
        json={"question": "valid", "similarity_threshold": 1.0},
    )

    assert invalid.status_code == 422
    assert invalid.json()["error"]["code"] == "validation_error"
    assert filtered.status_code == 200
    assert filtered.json()["retrieved_chunks"] == []
    assert filtered.json()["sources"] == []


def test_chat_restricts_retrieval_to_selected_documents(rag_client, monkeypatch) -> None:
    monkeypatch.setattr(
        llm_service,
        "generate_with_usage",
        Mock(
            return_value=LLMGeneration(
                answer="Answer [1].",
                input_tokens=None,
                output_tokens=None,
            )
        ),
    )
    first = _upload(rag_client, "first.txt", b"First indexed source.")
    second = _upload(rag_client, "second.txt", b"Second indexed source.")
    first_id = first.json()["id"]
    second_id = second.json()["id"]
    rag_client.post(f"/api/v1/documents/{first_id}/process")
    rag_client.post(f"/api/v1/documents/{second_id}/process")

    response = rag_client.post(
        "/api/v1/chat/query",
        json={"question": "Find this source", "document_ids": [second_id]},
    )

    assert response.status_code == 200
    assert response.json()["retrieved_chunks"]
    assert {
        chunk["document_id"] for chunk in response.json()["retrieved_chunks"]
    } == {second_id}


def test_chat_supports_hybrid_and_bm25_retrieval_with_reranking(
    rag_client,
    monkeypatch,
) -> None:
    monkeypatch.setattr(
        llm_service,
        "generate_with_usage",
        Mock(
            return_value=LLMGeneration(
                answer="The system combines BM25 and vector search [1].",
                input_tokens=12,
                output_tokens=8,
            )
        ),
    )
    uploaded = _upload(
        rag_client,
        "hybrid.txt",
        b"BM25 keyword ranking combines with semantic vector search.",
    )
    document_id = uploaded.json()["id"]
    rag_client.post(f"/api/v1/documents/{document_id}/process")

    for strategy in ("hybrid", "bm25"):
        response = rag_client.post(
            "/api/v1/chat/query",
            json={
                "question": "How does BM25 keyword ranking work?",
                "document_ids": [document_id],
                "retrieval_strategy": strategy,
                "rerank": True,
                "vector_weight": 0.65,
                "top_k": 2,
            },
        )

        assert response.status_code == 200
        assert response.json()["retrieved_chunks"][0]["document_id"] == document_id
        assert (
            response.json()["sources"][0]["filename"]
            == response.json()["retrieved_chunks"][0]["filename"]
        )


def test_chat_provider_failure_returns_safe_service_unavailable(
    rag_client,
    monkeypatch,
) -> None:
    uploaded = _upload(rag_client, "provider.txt", b"Provider failure source.")
    document_id = uploaded.json()["id"]
    rag_client.post(f"/api/v1/documents/{document_id}/process")
    monkeypatch.setattr(
        llm_service,
        "generate_with_usage",
        Mock(side_effect=ProviderUnavailableError("private provider message")),
    )

    response = rag_client.post(
        "/api/v1/chat/query",
        json={"question": "Ask about the source"},
    )

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "ai_provider_unavailable"
    assert "private provider message" not in response.text
    performance = rag_client.get("/api/v1/analytics/performance").json()
    assert performance["request_count"] == 1
    assert performance["failure_count"] == 1


def test_provider_failure_leaves_document_processed_and_records_index_failure(
    rag_client,
    monkeypatch,
) -> None:
    monkeypatch.setattr(
        embedding_service,
        "embed_documents",
        Mock(side_effect=ConnectionError("sensitive provider detail")),
    )
    uploaded = _upload(rag_client, "offline.txt", b"Processing survives AI outages.")
    document_id = uploaded.json()["id"]

    processed = rag_client.post(f"/api/v1/documents/{document_id}/process")
    index_status = rag_client.get(f"/api/v1/documents/{document_id}/index")
    persisted = rag_client.get(f"/api/v1/documents/{document_id}")

    assert processed.json()["status"] == "processed"
    assert index_status.json()["status"] == "failed"
    assert "sensitive provider detail" not in index_status.text
    assert persisted.json()["status"] == "processed"
    assert persisted.json()["indexing_status"] == "failed"


def test_partial_vector_write_is_hidden_until_retry_succeeds(
    rag_client,
    monkeypatch,
) -> None:
    monkeypatch.setattr(settings, "chunk_size", 100)
    monkeypatch.setattr(settings, "chunk_overlap", 0)
    monkeypatch.setattr(settings, "embedding_batch_size", 1)
    original_upsert = vector_store.upsert_chunks
    upsert_calls = 0

    def upsert_then_fail(**kwargs):
        nonlocal upsert_calls
        upsert_calls += 1
        original_upsert(**kwargs)
        if upsert_calls == 2:
            raise RuntimeError("simulated interrupted vector write")

    monkeypatch.setattr(vector_store, "upsert_chunks", upsert_then_fail)
    uploaded = _upload(rag_client, "partial.txt", b"repeatable words " * 40)
    document_id = uploaded.json()["id"]
    rag_client.post(f"/api/v1/documents/{document_id}/process")

    chunks = rag_client.get(f"/api/v1/documents/{document_id}/chunks").json()["items"]
    collection_name = vector_store.collection_name_for_model(
        embedding_service.model_name,
        embedding_service.dimensions,
    )
    indexed_ids = vector_store.get_existing_ids(
        collection_name,
        [chunk["id"] for chunk in chunks],
    )
    index_status = rag_client.get(f"/api/v1/documents/{document_id}/index")
    hidden = rag_client.post(
        "/api/v1/chat/query",
        json={"question": "Question about partially written vectors"},
    )

    assert len(chunks) > 2
    assert len(indexed_ids) == 2
    assert index_status.json()["status"] == "failed"
    assert hidden.json()["retrieved_chunks"] == []

    monkeypatch.setattr(vector_store, "upsert_chunks", original_upsert)
    retried = rag_client.post(f"/api/v1/documents/{document_id}/index")
    recovered_ids = vector_store.get_existing_ids(
        collection_name,
        [chunk["id"] for chunk in chunks],
    )

    assert retried.json()["status"] == "indexed"
    assert recovered_ids == {chunk["id"] for chunk in chunks}


def test_explicit_reindex_skips_existing_vectors_unless_forced(
    rag_client,
    monkeypatch,
) -> None:
    calls: list[list[str]] = []

    def embed_documents(texts):
        calls.append(list(texts))
        return [[1.0, 0.0, 0.0] for _ in texts]

    monkeypatch.setattr(embedding_service, "embed_documents", embed_documents)
    uploaded = _upload(rag_client, "stable.txt", b"Stable chunk identifier.")
    document_id = uploaded.json()["id"]
    rag_client.post(f"/api/v1/documents/{document_id}/process")
    initial_call_count = len(calls)

    with database_session.SessionLocal() as session:
        document = session.get(Document, document_id)
        assert document is not None
        result = document_indexing_service.index_document(
            session,
            document_id,
        )

    assert result.status == "indexed"
    assert len(calls) == initial_call_count

    forced = rag_client.post(f"/api/v1/documents/{document_id}/index")
    assert forced.status_code == 200
    assert forced.json()["status"] == "indexed"
    assert len(calls) == initial_call_count + 1

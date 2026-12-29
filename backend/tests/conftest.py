from collections.abc import Iterator
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.database import session as database_session
from app.main import app
from app.repositories import database as database_repository
from app.services.documents.service import document_service
from app.services.rag.embeddings import embedding_service
from app.services.rag.vector_store import vector_store


def _configure_test_database(tmp_path, monkeypatch):
    test_engine = create_engine(
        f"sqlite:///{tmp_path / 'documents-test.db'}",
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(test_engine, "connect")
    def enable_foreign_keys(connection, record) -> None:
        del record
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    monkeypatch.setattr(database_session, "engine", test_engine)
    monkeypatch.setattr(
        database_session,
        "SessionLocal",
        sessionmaker(bind=test_engine, autoflush=False, expire_on_commit=False),
    )
    monkeypatch.setattr(database_repository, "engine", test_engine)
    monkeypatch.setattr(settings, "storage_dir", tmp_path / "storage")
    monkeypatch.setattr(
        settings,
        "chromadb_persist_directory",
        tmp_path / "chroma",
    )
    return test_engine


@pytest.fixture
def document_client(tmp_path, monkeypatch) -> Iterator[TestClient]:
    test_engine = _configure_test_database(tmp_path, monkeypatch)
    monkeypatch.setattr(
        document_service.indexing_service,
        "index_document",
        Mock(return_value=None),
    )
    try:
        with TestClient(app) as client:
            yield client
    finally:
        test_engine.dispose()


@pytest.fixture
def rag_client(tmp_path, monkeypatch) -> Iterator[TestClient]:
    test_engine = _configure_test_database(tmp_path, monkeypatch)
    monkeypatch.setattr(embedding_service, "dimensions", 3)

    def deterministic_documents(texts: list[str]) -> list[list[float]]:
        return [[1.0, 0.0, 0.0] for _ in texts]

    monkeypatch.setattr(
        embedding_service,
        "embed_documents",
        deterministic_documents,
    )
    monkeypatch.setattr(
        embedding_service,
        "embed_query",
        Mock(return_value=[1.0, 0.0, 0.0]),
    )
    monkeypatch.setattr(vector_store, "_client", None)
    monkeypatch.setattr(vector_store, "_collections", {})
    try:
        with TestClient(app) as client:
            yield client
    finally:
        test_engine.dispose()


@pytest.fixture
def ollama_client(tmp_path, monkeypatch) -> Iterator[TestClient]:
    test_engine = _configure_test_database(tmp_path, monkeypatch)
    monkeypatch.setattr(settings, "llm_provider", "ollama")
    monkeypatch.setattr(settings, "chat_model", "llama3.2")
    monkeypatch.setattr(settings, "embedding_model", "nomic-embed-text")
    monkeypatch.setattr(settings, "embedding_dimensions", 768)
    monkeypatch.setattr(embedding_service, "model_name", "nomic-embed-text")
    monkeypatch.setattr(embedding_service, "dimensions", 768)
    monkeypatch.setattr(embedding_service, "_embeddings", None)
    monkeypatch.setattr(vector_store, "_client", None)
    monkeypatch.setattr(vector_store, "_collections", {})
    try:
        with TestClient(app) as client:
            yield client
    finally:
        test_engine.dispose()

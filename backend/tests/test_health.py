from sqlalchemy import text
from sqlalchemy.pool import StaticPool

from app.database import session as database_session
from app.database.session import check_database_connection
from app.services.system import system_status_service


def test_health_reports_application_and_database_status(
    document_client,
    monkeypatch,
) -> None:
    monkeypatch.setattr(
        system_status_service,
        "get_ollama_status",
        lambda: "available",
    )
    response = document_client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "api_version": "v1",
        "database": "connected",
        "ollama": "available",
    }


def test_database_connectivity_check_succeeds() -> None:
    assert check_database_connection() is True


def test_sqlite_memory_database_uses_a_shared_connection_pool(monkeypatch) -> None:
    monkeypatch.setattr(database_session.settings, "database_url", "sqlite:///:memory:")
    memory_engine = database_session._create_engine()
    try:
        assert isinstance(memory_engine.pool, StaticPool)
        with memory_engine.begin() as connection:
            connection.execute(text("CREATE TABLE memory_probe (id INTEGER)"))
        with memory_engine.connect() as connection:
            assert connection.execute(
                text("SELECT COUNT(*) FROM memory_probe")
            ).scalar_one() == 0
    finally:
        memory_engine.dispose()


def test_health_reports_degraded_status_when_database_is_unavailable(
    document_client,
    monkeypatch,
) -> None:
    monkeypatch.setattr(
        "app.services.system.system_status_service.get_ollama_status",
        lambda: "unavailable",
    )
    monkeypatch.setattr(
        "app.services.system.check_database_connection",
        lambda: False,
    )

    response = document_client.get("/api/v1/health")

    assert response.status_code == 503
    assert response.json() == {
        "status": "degraded",
        "api_version": "v1",
        "database": "disconnected",
        "ollama": "unavailable",
    }

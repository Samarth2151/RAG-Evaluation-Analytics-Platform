from collections.abc import Generator
from pathlib import Path
import sqlite3

from sqlalchemy import URL, create_engine, event, make_url
from sqlalchemy.engine import Engine, URL as SQLAlchemyURL
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.database.migrations import upgrade_database


def _database_url() -> str | SQLAlchemyURL:
    if settings.database_url:
        return settings.database_url
    return URL.create(
        "sqlite",
        database=str(settings.storage_dir / "rag_evaluation.db"),
    )


def _create_engine() -> Engine:
    database_url = _database_url()
    url = make_url(database_url) if isinstance(database_url, str) else database_url
    connect_args = (
        {
            "check_same_thread": False,
            "timeout": settings.sqlite_busy_timeout,
        }
        if url.drivername.startswith("sqlite")
        else {}
    )
    engine_options: dict[str, object] = {
        "connect_args": connect_args,
        "pool_pre_ping": True,
    }
    if url.drivername.startswith("sqlite") and url.database in (
        None,
        "",
        ":memory:",
    ):
        engine_options["poolclass"] = StaticPool
    database_engine = create_engine(url, **engine_options)

    if url.drivername.startswith("sqlite"):
        event.listen(database_engine, "connect", _enable_sqlite_foreign_keys)
    return database_engine


def _enable_sqlite_foreign_keys(
    connection: sqlite3.Connection,
    record: object,
) -> None:
    del record
    cursor = connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


engine = _create_engine()
SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    expire_on_commit=False,
)


def initialize_database() -> None:
    database_url = make_url(str(engine.url))
    database_path = database_url.database
    if database_url.drivername.startswith("sqlite") and database_path not in (
        None,
        "",
        ":memory:",
    ):
        Path(database_path).expanduser().resolve().parent.mkdir(
            parents=True, exist_ok=True
        )
    else:
        settings.storage_dir.mkdir(parents=True, exist_ok=True)

    import app.models

    upgrade_database(engine)


def get_db() -> Generator[Session, None, None]:
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def check_database_connection() -> bool:
    from app.repositories.database import check_database_connection as check

    return check()

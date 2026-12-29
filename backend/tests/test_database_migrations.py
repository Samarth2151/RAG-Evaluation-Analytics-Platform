from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import Session

from app.core.config import PROJECT_ROOT
from app.database.base import Base
from app.database.migrations import BASELINE_REVISION, upgrade_database
from app.models.evaluation import EvaluationDatasetRecord


def _config(connection) -> Config:
    config = Config(str(Path(PROJECT_ROOT, "backend", "alembic.ini")))
    config.set_main_option(
        "script_location",
        str(PROJECT_ROOT / "backend" / "migrations"),
    )
    config.attributes["connection"] = connection
    return config


def test_fresh_database_migrates_and_protected_baseline_downgrade_preserves_data(
    tmp_path,
) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'fresh.db'}")
    try:
        upgrade_database(engine)
        tables = set(inspect(engine).get_table_names())
        assert "background_jobs" in tables
        assert "evaluation_datasets" in tables

        with Session(engine) as session:
            session.add(EvaluationDatasetRecord(id="dataset-1", name="Preserved"))
            session.commit()
        with engine.connect() as connection:
            config = _config(connection)
            command.downgrade(config, BASELINE_REVISION)
            with pytest.raises(RuntimeError, match="cannot be downgraded"):
                command.downgrade(config, "base")

        with engine.connect() as connection:
            assert connection.scalar(
                text(
                    "SELECT name FROM evaluation_datasets WHERE id = 'dataset-1'"
                )
            ) == "Preserved"
            assert connection.scalar(text("SELECT version_num FROM alembic_version")) == (
                BASELINE_REVISION
            )
    finally:
        engine.dispose()


def test_jobs_migration_downgrade_refuses_to_delete_job_records(tmp_path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'jobs.db'}")
    try:
        upgrade_database(engine)
        with engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO background_jobs "
                    "(id, job_type, status, payload, progress, message, attempt_count) "
                    "VALUES ('job-1', 'evaluation', 'completed', '{}', 100, "
                    "'Done', 1)"
                )
            )
        with engine.connect() as connection:
            with pytest.raises(RuntimeError, match="refusing to drop"):
                command.downgrade(
                    _config(connection),
                    BASELINE_REVISION,
                )
        with engine.connect() as connection:
            assert connection.scalar(
                text("SELECT id FROM background_jobs WHERE id = 'job-1'")
            ) == "job-1"
    finally:
        engine.dispose()


def test_legacy_create_all_database_is_adopted_without_losing_records(tmp_path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'legacy.db'}")
    legacy_tables = [
        table
        for table in Base.metadata.sorted_tables
        if table.name != "background_jobs"
    ]
    try:
        Base.metadata.create_all(engine, tables=legacy_tables)
        with Session(engine) as session:
            session.add(EvaluationDatasetRecord(id="legacy-dataset", name="Legacy"))
            session.commit()

        upgrade_database(engine)

        with engine.connect() as connection:
            assert connection.scalar(
                text(
                    "SELECT name FROM evaluation_datasets "
                    "WHERE id = 'legacy-dataset'"
                )
            ) == "Legacy"
            assert "background_jobs" in inspect(connection).get_table_names()
            assert connection.scalar(text("SELECT version_num FROM alembic_version")) == (
                "96130ed671fe"
            )
    finally:
        engine.dispose()

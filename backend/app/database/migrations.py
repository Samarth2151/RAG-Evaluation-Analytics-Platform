from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect
from sqlalchemy.engine import Engine

from app.core.config import PROJECT_ROOT
from app.database.base import Base

BASELINE_REVISION = "1ae1058a0561"
JOB_REVISION = "96130ed671fe"
JOB_TABLE = "background_jobs"


def upgrade_database(engine: Engine) -> None:
    config = _alembic_config()
    inspector = inspect(engine)
    existing_tables = set(inspector.get_table_names())
    has_version_table = "alembic_version" in existing_tables
    legacy_tables = existing_tables.intersection(Base.metadata.tables)

    if not has_version_table and legacy_tables:
        baseline_tables = [
            table
            for table in Base.metadata.sorted_tables
            if table.name != JOB_TABLE
        ]
        _validate_existing_columns(inspector, legacy_tables)
        Base.metadata.create_all(bind=engine, tables=baseline_tables)
        with engine.connect() as connection:
            config.attributes["connection"] = connection
            command.stamp(config, BASELINE_REVISION)
            command.upgrade(config, "head")
    else:
        with engine.connect() as connection:
            config.attributes["connection"] = connection
            command.upgrade(config, "head")


def _alembic_config() -> Config:
    config = Config(str(Path(PROJECT_ROOT, "backend", "alembic.ini")))
    config.set_main_option("script_location", str(PROJECT_ROOT / "backend" / "migrations"))
    return config


def _validate_existing_columns(
    inspector,
    existing_tables: set[str],
) -> None:
    incompatible: list[str] = []
    for table_name in sorted(existing_tables):
        table = Base.metadata.tables[table_name]
        actual_columns = {
            column["name"] for column in inspector.get_columns(table_name)
        }
        missing_columns = sorted(
            column.name for column in table.columns if column.name not in actual_columns
        )
        if missing_columns:
            incompatible.append(f"{table_name}: {', '.join(missing_columns)}")
    if incompatible:
        details = "; ".join(incompatible)
        raise RuntimeError(
            "The existing SQLite schema does not match the Phase 6 baseline "
            f"({details}). Back up the database and apply a reviewed migration."
        )

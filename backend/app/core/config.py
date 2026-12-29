import re
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError

PROJECT_ROOT = Path(__file__).resolve().parents[3]
ALLOWED_LOG_LEVELS = {"CRITICAL", "ERROR", "WARNING", "INFO", "DEBUG"}


class Settings(BaseSettings):
    app_name: str = Field(default="RAG Evaluation & Analytics Platform", min_length=1)
    app_version: str = Field(default="0.1.0", min_length=1)
    environment: Literal["development", "test", "production"] = "development"
    log_level: str = "INFO"
    api_prefix: str = "/api/v1"
    database_url: str | None = None
    storage_dir: Path = PROJECT_ROOT / "storage"
    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]
    sqlite_busy_timeout: int = Field(default=5, ge=1, le=60)
    max_upload_size_mb: int = Field(default=25, ge=1, le=1024)
    max_request_size_mb: int = Field(default=10, ge=1, le=100)
    max_docx_uncompressed_size_mb: int = Field(default=100, ge=1, le=2048)
    max_extracted_text_chars: int = Field(default=10_000_000, ge=1_000, le=100_000_000)
    max_pdf_pages: int = Field(default=5_000, ge=1, le=100_000)
    chunk_size: int = Field(default=1_000, ge=100, le=100_000)
    chunk_overlap: int = Field(default=150, ge=0, le=99_999)
    ollama_base_url: str = "http://localhost:11434"
    embedding_model: str = "nomic-embed-text"
    embedding_batch_size: int = Field(default=32, ge=1, le=256)
    embedding_dimensions: int = Field(default=768, ge=1, le=8192)
    chat_model: str = "llama3.2"
    llm_provider: Literal["ollama", "gemini"] = "ollama"
    evaluation_provider: Literal["ollama", "gemini"] | None = None
    evaluation_model: str | None = None
    evaluation_timeout_seconds: int = Field(default=120, ge=1, le=600)
    evaluation_metric_retries: int = Field(default=1, ge=0, le=3)
    evaluation_metric_retry_delay_seconds: float = Field(
        default=0.25, ge=0.0, le=5.0
    )
    evaluation_import_max_size_mb: int = Field(default=5, ge=1, le=100)
    max_evaluation_samples: int = Field(default=1_000, ge=1, le=10_000)
    gemini_api_key: SecretStr | None = None
    chromadb_persist_directory: Path = PROJECT_ROOT / "storage" / "chroma"
    retrieval_top_k: int = Field(default=5, ge=1, le=50)
    retrieval_vector_weight: float = Field(default=0.5, ge=0.0, le=1.0)
    similarity_threshold: float = Field(default=0.15, ge=0.0, le=1.0)
    generation_temperature: float = Field(default=0.0, ge=0.0, le=1.0)
    ai_timeout_seconds: int = Field(default=60, ge=1, le=600)
    model_discovery_timeout_seconds: int = Field(default=3, ge=1, le=30)
    background_job_lease_seconds: int = Field(default=180, ge=30, le=3_600)

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / "backend" / ".env",
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="ignore",
    )

    @field_validator("log_level", mode="before")
    @classmethod
    def validate_log_level(cls, value: str) -> str:
        if not isinstance(value, str):
            raise ValueError("log_level must be a string")
        normalized = value.upper()
        if normalized not in ALLOWED_LOG_LEVELS:
            raise ValueError("log_level must be a standard Python logging level")
        return normalized

    @field_validator("api_prefix")
    @classmethod
    def validate_api_prefix(cls, value: str) -> str:
        if re.fullmatch(r"/[A-Za-z0-9_-]+(?:/[A-Za-z0-9_-]+)*", value) is None:
            raise ValueError("api_prefix must be a slash-prefixed path")
        return value

    @field_validator("cors_origins")
    @classmethod
    def validate_cors_origins(cls, origins: list[str]) -> list[str]:
        normalized_origins = [origin.rstrip("/") for origin in origins]
        if any("*" in origin for origin in normalized_origins):
            raise ValueError("wildcard CORS origins are not allowed")
        for origin in normalized_origins:
            parsed = urlsplit(origin)
            if (
                parsed.scheme not in {"http", "https"}
                or not parsed.netloc
                or parsed.username is not None
                or parsed.password is not None
                or parsed.path
                or parsed.query
                or parsed.fragment
            ):
                raise ValueError("CORS origins must be HTTP(S) origins without paths")
            try:
                parsed.port
            except ValueError as exc:
                raise ValueError("CORS origin contains an invalid port") from exc
        return normalized_origins

    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, value: str | None) -> str | None:
        if value is None:
            return value
        try:
            parsed = make_url(value)
        except (ArgumentError, ValueError) as exc:
            raise ValueError("database_url must be a valid SQLite URL") from exc
        if not parsed.drivername.startswith("sqlite"):
            raise ValueError("database_url must use SQLite")
        if parsed.username or parsed.password or parsed.host:
            raise ValueError("SQLite database_url cannot contain credentials or a host")
        return value

    @field_validator("ollama_base_url")
    @classmethod
    def validate_ollama_base_url(cls, value: str) -> str:
        parsed = urlsplit(value)
        if (
            parsed.scheme not in {"http", "https"}
            or not parsed.netloc
            or parsed.username is not None
            or parsed.password is not None
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError("ollama_base_url must be an HTTP(S) URL without credentials")
        return value.rstrip("/")

    @field_validator("embedding_model", "chat_model")
    @classmethod
    def validate_model_name(cls, value: str) -> str:
        if not value.strip() or len(value) > 255:
            raise ValueError("model names must contain between 1 and 255 characters")
        return value.strip()

    @field_validator("evaluation_model")
    @classmethod
    def validate_evaluation_model(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if not value.strip() or len(value) > 255:
            raise ValueError("evaluation_model must contain between 1 and 255 characters")
        return value.strip()

    @field_validator("chromadb_persist_directory", mode="before")
    @classmethod
    def resolve_chromadb_directory(cls, value: str | Path) -> Path:
        path = Path(value).expanduser()
        return path if path.is_absolute() else (PROJECT_ROOT / path).resolve()

    @model_validator(mode="after")
    def validate_chunk_settings(self) -> "Settings":
        if self.chunk_overlap >= self.chunk_size:
            raise ValueError("chunk_overlap must be smaller than chunk_size")
        if (
            self.llm_provider == "gemini"
            or self.evaluation_provider == "gemini"
        ) and (
            self.gemini_api_key is None
            or not self.gemini_api_key.get_secret_value().strip()
        ):
            raise ValueError("gemini_api_key is required when llm_provider is gemini")
        return self

    @property
    def max_upload_size_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024

    @property
    def max_docx_uncompressed_size_bytes(self) -> int:
        return self.max_docx_uncompressed_size_mb * 1024 * 1024

settings = Settings()

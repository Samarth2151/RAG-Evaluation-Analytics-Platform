from app.core.errors import ApplicationError


class ProviderUnavailableError(ApplicationError):
    status_code = 503
    code = "ai_provider_unavailable"
    public_message = "The configured AI provider is unavailable."


class ModelUnavailableError(ApplicationError):
    status_code = 503
    code = "ai_model_unavailable"
    public_message = "The configured AI model is unavailable. Verify it is installed."


class InvalidEmbeddingError(ApplicationError):
    status_code = 502
    code = "invalid_embedding_response"
    public_message = "The embedding provider returned an invalid response."


class VectorStoreUnavailableError(ApplicationError):
    status_code = 503
    code = "vector_store_unavailable"
    public_message = "The vector database is unavailable."


class IndexConflictError(ApplicationError):
    status_code = 409
    code = "index_conflict"
    public_message = "The document index is already being changed."


def model_is_missing(exc: Exception) -> bool:
    message = str(exc).lower()
    return "model" in message and any(
        phrase in message
        for phrase in ("not found", "does not exist", "pull model", "no such")
    )

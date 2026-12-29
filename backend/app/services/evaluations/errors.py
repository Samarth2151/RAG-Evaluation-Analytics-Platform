from app.core.errors import ApplicationError


class EvaluationDatasetNotFoundError(ApplicationError):
    status_code = 404
    code = "evaluation_dataset_not_found"
    public_message = "The evaluation dataset was not found."

class EvaluationSampleNotFoundError(ApplicationError):
    status_code = 404
    code = "evaluation_sample_not_found"
    public_message = "The evaluation sample was not found."


class EvaluationNotFoundError(ApplicationError):
    status_code = 404
    code = "evaluation_not_found"
    public_message = "The evaluation run was not found."


class EvaluationDatasetInUseError(ApplicationError):
    status_code = 409
    code = "evaluation_dataset_in_use"
    public_message = (
        "This dataset is referenced by an evaluation run, comparison, or experiment."
    )


class InvalidEvaluationDatasetError(ApplicationError):
    status_code = 422
    code = "invalid_evaluation_dataset"
    public_message = "The imported evaluation dataset is invalid."

    def __init__(self, message: str | None = None) -> None:
        super().__init__(message)
        self.public_message = message or type(self).public_message


class EvaluationImportTooLargeError(ApplicationError):
    status_code = 413
    code = "evaluation_import_too_large"
    public_message = "The evaluation dataset import exceeds the configured size limit."


class EvaluationUnavailableError(ApplicationError):
    status_code = 503
    code = "evaluation_provider_unavailable"
    public_message = "The configured evaluation provider is unavailable."


class EmptyEvaluationDatasetError(ApplicationError):
    status_code = 422
    code = "empty_evaluation_dataset"
    public_message = "The evaluation dataset contains no samples."

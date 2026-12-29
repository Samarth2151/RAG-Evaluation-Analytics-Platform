from app.core.errors import ApplicationError


class JobNotFoundError(ApplicationError):
    status_code = 404
    code = "job_not_found"
    public_message = "The background job was not found."


class JobConflictError(ApplicationError):
    status_code = 409
    code = "job_conflict"
    public_message = "The background job cannot be changed in its current state."

    def __init__(self, message: str | None = None) -> None:
        super().__init__(message)
        self.public_message = message or type(self).public_message


class JobResultUnavailableError(ApplicationError):
    status_code = 409
    code = "job_result_unavailable"
    public_message = "The job result is not available yet."

    def __init__(self, message: str | None = None) -> None:
        super().__init__(message)
        self.public_message = message or type(self).public_message

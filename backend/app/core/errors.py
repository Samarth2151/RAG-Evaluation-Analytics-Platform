class ApplicationError(Exception):
    status_code = 400
    code = "application_error"
    public_message = "The request could not be completed."

    def __init__(self, message: str | None = None) -> None:
        self.message = message or self.public_message
        super().__init__(self.message)


class RequestTooLargeError(ApplicationError):
    status_code = 413
    code = "request_too_large"
    public_message = "The request body exceeds the configured size limit."

from app.core.errors import ApplicationError


class ComparisonNotFoundError(ApplicationError):
    status_code = 404
    code = "comparison_not_found"
    public_message = "The model comparison was not found."


class ExperimentNotFoundError(ApplicationError):
    status_code = 404
    code = "experiment_not_found"
    public_message = "The experiment was not found."


class ExperimentConflictError(ApplicationError):
    status_code = 409
    code = "experiment_conflict"
    public_message = "The experiment cannot be changed in its current state."

    def __init__(self, message: str | None = None) -> None:
        super().__init__(message)
        self.public_message = message or type(self).public_message


class InvalidAnalyticsDateRangeError(ApplicationError):
    status_code = 422
    code = "invalid_analytics_date_range"
    public_message = "start_date must not be later than end_date."

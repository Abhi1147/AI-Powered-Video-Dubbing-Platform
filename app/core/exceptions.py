"""Domain exceptions - mapped to HTTP responses in main.py exception handlers."""


class AppError(Exception):
    """Base class for all application-raised errors."""

    status_code = 500
    error_code = "internal_error"

    def __init__(self, message: str, details: dict | None = None):
        super().__init__(message)
        self.message = message
        self.details = details or {}


class ValidationError(AppError):
    status_code = 400
    error_code = "validation_error"


class UnsupportedFormatError(ValidationError):
    error_code = "unsupported_format"


class FileTooLargeError(ValidationError):
    error_code = "file_too_large"


class VideoTooLongError(ValidationError):
    error_code = "video_too_long"


class JobNotFoundError(AppError):
    status_code = 404
    error_code = "job_not_found"


class JobStateError(AppError):
    """Raised e.g. when retrying a job that isn't in a failed state."""

    status_code = 409
    error_code = "invalid_job_state"


class ProviderError(AppError):
    """Raised when an AI provider call fails after exhausting fallbacks/retries."""

    status_code = 502
    error_code = "provider_error"


class RateLimitExceededError(AppError):
    status_code = 429
    error_code = "rate_limit_exceeded"


class StorageError(AppError):
    status_code = 500
    error_code = "storage_error"

"""Typed application errors mapped to clean JSON responses."""


class AppError(Exception):
    status_code = 500
    code = "internal_error"

    def __init__(self, message: str, *, code: str | None = None, status_code: int | None = None):
        super().__init__(message)
        self.message = message
        if code:
            self.code = code
        if status_code:
            self.status_code = status_code


class InvalidImageError(AppError):
    status_code = 400
    code = "invalid_image"


class FileTooLargeError(AppError):
    status_code = 413
    code = "file_too_large"


class ConfigurationError(AppError):
    status_code = 503
    code = "configuration_error"


class UpstreamError(AppError):
    """Roboflow returned an error or an unexpected response."""

    status_code = 502
    code = "roboflow_error"


class UpstreamTimeoutError(AppError):
    status_code = 504
    code = "roboflow_timeout"


class NotFoundError(AppError):
    status_code = 404
    code = "not_found"

"""Standardised error envelope for API responses."""

from pydantic import BaseModel, Field


class ErrorDetail(BaseModel):
    """Structured error information."""

    code: str = Field(description="Machine-readable error code")
    message: str = Field(description="Human-readable error message")
    target: str | None = Field(
        default=None, description="Error target field or resource")


class ErrorResponse(BaseModel):
    """Top-level error response wrapper."""

    error: ErrorDetail
    request_id: str | None = Field(
        default=None, description="Correlation request identifier")


class ApiValidationError(Exception):
    """Raised when API request validation or pipeline processing fails."""

    def __init__(self, error_response: ErrorResponse) -> None:
        self.error_response = error_response
        super().__init__(error_response.error.message)

"""Shared API schemas including the standard error envelope."""

from pydantic import BaseModel


class ErrorEnvelope(BaseModel):
    """Standardized API error response envelope."""

    code: str
    message: str
    request_id: str
    retryable: bool = False

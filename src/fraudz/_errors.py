"""Exceptions raised by the client. All inherit from FraudzError."""

from __future__ import annotations

from typing import Any


class FraudzError(Exception):
    """Base class for every error raised by this library."""


class APIConnectionError(FraudzError):
    """The API couldn't be reached (network error or timeout), after any retries."""


class APIError(FraudzError):
    """The API answered with an error status."""

    def __init__(self, message: str, *, status_code: int, body: Any | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.body = body

    def __str__(self) -> str:
        return f"{self.status_code}: {self.message}"


class AuthenticationError(APIError):
    """401: the secret API key is missing, malformed or revoked."""


class PlanLimitError(APIError):
    """402: the plan's monthly sessions are used up. Upgrade under Billing in the dashboard."""


class NotFoundError(APIError):
    """404: the lead, session or visitor doesn't exist for this site."""


class ValidationError(APIError):
    """422: the request was rejected, for example a lead check without email or phone."""


class RateLimitError(APIError):
    """429: too many requests. Slow down and try again later."""


class SignatureVerificationError(FraudzError):
    """A webhook's Fraudz-Signature header is missing, malformed, too old or doesn't match."""


def error_for_status(status_code: int, message: str, body: Any) -> APIError:
    cls = {
        401: AuthenticationError,
        402: PlanLimitError,
        404: NotFoundError,
        422: ValidationError,
        429: RateLimitError,
    }.get(status_code, APIError)
    return cls(message, status_code=status_code, body=body)

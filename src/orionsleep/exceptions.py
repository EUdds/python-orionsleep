"""Exceptions for the Orion Sleep API client."""

from __future__ import annotations

from typing import Any


class OrionSleepError(Exception):
    """Base exception for all Orion Sleep client errors."""


class OrionSleepConnectionError(OrionSleepError):
    """Network or timeout error communicating with Orion Sleep."""


class OrionSleepApiError(OrionSleepError):
    """HTTP error response from the Orion Sleep API."""

    def __init__(
        self,
        message: str,
        *,
        status: int,
        code: str | None = None,
        retry_after: float | None = None,
    ) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.retry_after = retry_after

    def __repr__(self) -> str:
        return (
            f"{type(self).__name__}(message={self.message!r}, status={self.status!r}, "
            f"code={self.code!r}, retry_after={self.retry_after!r})"
        )


class OrionSleepAuthError(OrionSleepApiError):
    """HTTP 401 / ``unauthorized`` error response."""


class OrionSleepRateLimitError(OrionSleepApiError):
    """HTTP 429 / ``rate_limited`` error response."""


def error_from_response(
    status: int,
    payload: Any,
    *,
    retry_after: float | None = None,
) -> OrionSleepApiError:
    """Build an ``OrionSleepApiError`` from an API error response."""
    code: str | None = None
    message: str | None = None

    if isinstance(payload, dict) and isinstance(error_obj := payload.get("error"), dict):
        if isinstance(raw_code := error_obj.get("code"), str):
            code = raw_code
        if isinstance(raw_msg := error_obj.get("message"), str):
            message = raw_msg

    if message is None:
        message = (
            payload.strip()
            if isinstance(payload, str) and payload.strip()
            else f"Orion Sleep API error (HTTP {status})"
        )

    if code == "unauthorized" or (code is None and status == 401):
        exc_cls: type[OrionSleepApiError] = OrionSleepAuthError
    elif code == "rate_limited" or (code is None and status == 429):
        exc_cls = OrionSleepRateLimitError
    else:
        exc_cls = OrionSleepApiError

    return exc_cls(message, status=status, code=code, retry_after=retry_after)

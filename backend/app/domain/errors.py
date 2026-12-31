"""Domain-level error types with safe client-facing metadata."""

from __future__ import annotations

import time


class LedgerError(Exception):
    """Base error for domain/pipeline failures."""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        field: str | None = None,
        source_row_number: int | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.field = field
        self.source_row_number = source_row_number


class FileValidationError(LedgerError):
    """Raised when a file or mapping cannot be accepted (HTTP 422)."""


class PayloadTooLargeError(LedgerError):
    """Raised when byte or row caps are exceeded (HTTP 413)."""


class UnsupportedMediaTypeError(LedgerError):
    """Raised when upload content type is unsupported (HTTP 415)."""


class StatementNotFoundError(LedgerError):
    """Raised when a requested statement does not exist (HTTP 404)."""


class IngestionTimeoutError(LedgerError):
    """Raised when synchronous ingestion exceeds the configured deadline (HTTP 503)."""


def remaining_deadline_seconds(deadline_monotonic: float) -> float:
    """Return remaining seconds before the ingestion deadline, or raise IngestionTimeoutError."""
    remaining = deadline_monotonic - time.monotonic()
    if remaining <= 0:
        raise IngestionTimeoutError(
            code="INGESTION_TIMEOUT",
            message="Ingestion exceeded the configured processing deadline.",
        )
    return remaining

"""Centralized HTTP error mapping using the stable ProblemResponse shape."""

from __future__ import annotations

import logging
from uuid import uuid4

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.contracts.common import ProblemResponse
from app.domain.errors import (
    FileValidationError,
    IngestionTimeoutError,
    PayloadTooLargeError,
    StatementNotFoundError,
    UnsupportedMediaTypeError,
)

logger = logging.getLogger(__name__)


def _request_id(request: Request) -> str:
    rid = getattr(request.state, "request_id", None)
    if isinstance(rid, str) and rid:
        return rid
    return str(uuid4())


def _problem_response(
    *,
    status_code: int,
    code: str,
    message: str,
    request_id: str,
    field: str | None = None,
    source_row_number: int | None = None,
) -> JSONResponse:
    payload = ProblemResponse(
        code=code,
        message=message,
        field=field,
        source_row_number=source_row_number,
        request_id=request_id,
    )
    return JSONResponse(
        status_code=status_code,
        content=payload.model_dump(mode="json"),
        headers={"X-Request-ID": request_id},
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Register safe, uniform exception handlers without exposing raw statement data."""

    @app.exception_handler(UnsupportedMediaTypeError)
    async def handle_unsupported_media_type(
        request: Request, exc: UnsupportedMediaTypeError
    ) -> JSONResponse:
        return _problem_response(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            code=exc.code,
            message=exc.message,
            request_id=_request_id(request),
            field=exc.field,
            source_row_number=exc.source_row_number,
        )

    @app.exception_handler(PayloadTooLargeError)
    async def handle_payload_too_large(
        request: Request, exc: PayloadTooLargeError
    ) -> JSONResponse:
        return _problem_response(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            code=exc.code,
            message=exc.message,
            request_id=_request_id(request),
            field=exc.field,
            source_row_number=exc.source_row_number,
        )

    @app.exception_handler(FileValidationError)
    async def handle_file_validation_error(
        request: Request, exc: FileValidationError
    ) -> JSONResponse:
        return _problem_response(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            code=exc.code,
            message=exc.message,
            request_id=_request_id(request),
            field=exc.field,
            source_row_number=exc.source_row_number,
        )

    @app.exception_handler(StatementNotFoundError)
    async def handle_not_found(request: Request, exc: StatementNotFoundError) -> JSONResponse:
        return _problem_response(
            status_code=status.HTTP_404_NOT_FOUND,
            code=exc.code,
            message=exc.message,
            request_id=_request_id(request),
        )

    @app.exception_handler(IngestionTimeoutError)
    async def handle_ingestion_timeout(
        request: Request, exc: IngestionTimeoutError
    ) -> JSONResponse:
        rid = _request_id(request)
        logger.warning("Ingestion timed out request_id=%s", rid)
        return _problem_response(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            code=exc.code,
            message=exc.message,
            request_id=rid,
        )

    @app.exception_handler(SQLAlchemyError)
    async def handle_database_error(request: Request, _exc: SQLAlchemyError) -> JSONResponse:
        rid = _request_id(request)
        logger.error("Database operation failed request_id=%s", rid)
        return _problem_response(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            code="DATABASE_UNAVAILABLE",
            message="Database is temporarily unavailable.",
            request_id=rid,
        )

    @app.exception_handler(RequestValidationError)
    async def handle_request_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        first_error = exc.errors()[0] if exc.errors() else {}
        loc = first_error.get("loc", ())
        field_name = str(loc[-1]) if loc else None
        message = str(first_error.get("msg", "Invalid request parameter."))
        return _problem_response(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            code="INVALID_REQUEST",
            message=message,
            request_id=_request_id(request),
            field=field_name,
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_exception(
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        return _problem_response(
            status_code=exc.status_code,
            code=f"HTTP_{exc.status_code}",
            message=str(exc.detail) if exc.detail else "Request failed.",
            request_id=_request_id(request),
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, _exc: Exception) -> JSONResponse:
        rid = _request_id(request)
        logger.error("Unhandled internal error request_id=%s", rid)
        return _problem_response(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            code="INTERNAL_ERROR",
            message="An unexpected internal error occurred.",
            request_id=rid,
        )

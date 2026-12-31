"""FastAPI application entry point for the local synthetic-only ledger backend."""

from __future__ import annotations

import logging
from uuid import uuid4

from fastapi import FastAPI, Request, Response

from app.api.errors import register_exception_handlers
from app.api.upload_limit import UploadBodyLimitMiddleware
from app.api.v1 import health, statements
from app.config.settings import get_settings


def create_app() -> FastAPI:
    """Construct and configure the FastAPI application instance."""
    settings = get_settings()

    logging.basicConfig(
        level=settings.log_level.upper(),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )

    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description=(
            "Local, single-tenant, synthetic-data-only Indian bank statement ledger API "
            "(Phases 1–4). Not for real customer data or production use."
        ),
    )
    app.add_middleware(UploadBodyLimitMiddleware, max_file_bytes=settings.max_upload_bytes)

    @app.middleware("http")
    async def attach_request_id(request: Request, call_next) -> Response:
        incoming = request.headers.get("X-Request-ID", "").strip()
        request_id = incoming[:128] if incoming else str(uuid4())
        request.state.request_id = request_id
        response: Response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response

    register_exception_handlers(app)

    app.include_router(health.router)
    app.include_router(statements.router, prefix=settings.api_prefix)

    return app


app = create_app()

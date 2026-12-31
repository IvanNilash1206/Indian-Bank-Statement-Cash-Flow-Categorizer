"""Liveness and database-backed readiness endpoints."""

from __future__ import annotations

from fastapi import APIRouter, status
from sqlalchemy.exc import SQLAlchemyError

from app.contracts.common import HealthResponse, ProblemResponse, ReadinessResponse
from app.repositories.database import check_database_ready

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse, status_code=status.HTTP_200_OK)
def health() -> HealthResponse:
    """Process liveness check."""
    return HealthResponse(status="ok")


@router.get(
    "/ready",
    response_model=ReadinessResponse,
    responses={503: {"model": ProblemResponse}},
    status_code=status.HTTP_200_OK,
)
def ready() -> ReadinessResponse:
    """Readiness check that succeeds only when PostgreSQL is reachable."""
    try:
        check_database_ready()
    except SQLAlchemyError:
        raise
    return ReadinessResponse(status="ready", database="ok")

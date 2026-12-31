"""Thin HTTP routes for synthetic statement upload and deterministic ledger reads."""

from __future__ import annotations

from datetime import date
from uuid import UUID

from fastapi import HTTPException, APIRouter, Depends, File, Form, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.contracts.corrections import CorrectionRequest, CorrectionResponse
from app.services.correction_service import CorrectionService, StaleCategoryError
from app.config.settings import Settings, get_settings
from app.contracts.cash_flow import CashFlowAnalysisResponse
from app.contracts.common import ProblemResponse
from app.contracts.issues import IssueListResponse
from app.contracts.statements import StatementResponse, StatementListResponse, SourceRowResponse
from app.contracts.summary import MonthlySummaryResponse
from app.contracts.transactions import TransactionListResponse
from app.domain.enums import Direction, IssueSeverity
from app.domain.errors import PayloadTooLargeError, UnsupportedMediaTypeError
from app.repositories.database import get_db_session
from app.services.statement_service import StatementService

router = APIRouter(prefix="/statements", tags=["statements"])

_ALLOWED_MEDIA_TYPES = frozenset({"text/csv", "application/csv"})
_STREAM_CHUNK_BYTES = 64 * 1024


def _get_service(
    session: Session = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> StatementService:
    return StatementService(session=session, settings=settings)


async def _read_bounded_csv(file: UploadFile, max_bytes: int) -> bytes:
    """Stream upload in chunks and stop immediately when byte cap is exceeded."""
    raw_content_type = (file.content_type or "").split(";", 1)[0].strip().lower()
    if raw_content_type not in _ALLOWED_MEDIA_TYPES:
        raise UnsupportedMediaTypeError(
            code="UNSUPPORTED_MEDIA_TYPE",
            message="Unsupported media type; expected text/csv or application/csv.",
            field="file",
        )

    buffer = bytearray()
    total = 0
    while True:
        chunk = await file.read(_STREAM_CHUNK_BYTES)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise PayloadTooLargeError(
                code="PAYLOAD_TOO_LARGE",
                message=f"Uploaded file exceeds maximum allowed size ({max_bytes} bytes).",
                field="file",
            )
        buffer.extend(chunk)

    return bytes(buffer)


@router.post(
    "",
    response_model=StatementResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        413: {"model": ProblemResponse},
        415: {"model": ProblemResponse},
        422: {"model": ProblemResponse},
        503: {"model": ProblemResponse},
    },
)
async def upload_statement(
    file: UploadFile = File(...),
    mapping_id: str = Form(..., min_length=1),
    mapping_version: str = Form(..., min_length=1),
    settings: Settings = Depends(get_settings),
    service: StatementService = Depends(_get_service),
) -> StatementResponse:
    """Upload one synthetic CSV statement using an explicit versioned mapping."""
    try:
        content = await _read_bounded_csv(file, settings.max_upload_bytes)
    finally:
        await file.close()

    return service.ingest_csv_statement(
        content=content,
        source_filename=file.filename,
        mapping_id=mapping_id,
        mapping_version=mapping_version,
    )


@router.get("", response_model=StatementListResponse)
def list_statements(limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0),
                    service: StatementService = Depends(_get_service)):
    return service.list_statements(limit, offset)


@router.get("/{statement_id}/source-rows/{row_number}", response_model=SourceRowResponse)
def get_source_row(statement_id: UUID, row_number: int,
                   service: StatementService = Depends(_get_service)):
    return service.get_source_row(statement_id, row_number)


@router.get(
    "/{statement_id}/cash-flow-analysis",
    response_model=CashFlowAnalysisResponse,
    status_code=status.HTTP_200_OK,
    responses={404: {"model": ProblemResponse}, 503: {"model": ProblemResponse}},
)
def get_cash_flow_analysis(
    statement_id: UUID,
    service: StatementService = Depends(_get_service),
) -> CashFlowAnalysisResponse:
    """Return versioned cash-flow metrics, recurring flows, and row evidence."""
    return service.get_cash_flow_analysis(statement_id)


@router.get(
    "/{statement_id}",
    response_model=StatementResponse,
    status_code=status.HTTP_200_OK,
    responses={404: {"model": ProblemResponse}, 503: {"model": ProblemResponse}},
)
def get_statement(
    statement_id: UUID,
    service: StatementService = Depends(_get_service),
) -> StatementResponse:
    """Return statement metadata, row counts, reconciliation status, and issue counts."""
    return service.get_statement(statement_id)


@router.get(
    "/{statement_id}/transactions",
    response_model=TransactionListResponse,
    status_code=status.HTTP_200_OK,
    responses={
        404: {"model": ProblemResponse},
        422: {"model": ProblemResponse},
        503: {"model": ProblemResponse},
    },
)
def list_transactions(
    statement_id: UUID,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    direction: Direction | None = Query(default=None),
    service: StatementService = Depends(_get_service),
) -> TransactionListResponse:
    """Return paginated canonical transactions ordered by date ascending, then source row."""
    return service.list_transactions(
        statement_id,
        limit=limit,
        offset=offset,
        date_from=date_from,
        date_to=date_to,
        direction=direction,
    )


@router.get(
    "/{statement_id}/issues",
    response_model=IssueListResponse,
    status_code=status.HTTP_200_OK,
    responses={
        404: {"model": ProblemResponse},
        422: {"model": ProblemResponse},
        503: {"model": ProblemResponse},
    },
)
def list_issues(
    statement_id: UUID,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    severity: IssueSeverity | None = Query(default=None),
    code: str | None = Query(default=None),
    service: StatementService = Depends(_get_service),
) -> IssueListResponse:
    """Return paginated validation, normalization, and reconciliation issues."""
    return service.list_issues(
        statement_id,
        limit=limit,
        offset=offset,
        severity=severity,
        code=code,
    )


@router.get(
    "/{statement_id}/monthly-summary",
    response_model=MonthlySummaryResponse,
    status_code=status.HTTP_200_OK,
    responses={404: {"model": ProblemResponse}, 503: {"model": ProblemResponse}},
)
def get_monthly_summary(
    statement_id: UUID,
    service: StatementService = Depends(_get_service),
) -> MonthlySummaryResponse:
    """Return deterministic Phase 1 monthly credits, debits, and net cash flow with evidence."""
    return service.get_monthly_summary(statement_id)



@router.get("/{statement_id}/transactions/{transaction_id}/corrections", response_model=list[CorrectionResponse])
def correction_history(statement_id: UUID, transaction_id: UUID, session: Session = Depends(get_db_session)):
    return CorrectionService(session).history(statement_id, transaction_id)

@router.post("/{statement_id}/transactions/{transaction_id}/corrections", response_model=CorrectionResponse, status_code=201)
def correct_category(statement_id: UUID, transaction_id: UUID, request: CorrectionRequest, session: Session = Depends(get_db_session)):
    try:
        return CorrectionService(session).correct(statement_id, transaction_id, request)
    except StaleCategoryError:
        raise HTTPException(status_code=409, detail="Category changed since it was loaded; refresh before correcting.")

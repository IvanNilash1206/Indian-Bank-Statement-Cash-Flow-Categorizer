"""Local-only classification corrections; raw ledger stays immutable."""
from uuid import uuid4
from sqlalchemy import select
from app.contracts.corrections import CorrectionResponse
from app.domain.errors import FileValidationError, StatementNotFoundError
from app.repositories.models import TransactionRecord, CorrectionRecord

from app.domain.corrections import StaleCategoryError, validate_correction

class CorrectionRepository:
    def __init__(self, session):
        self.session = session

    def transaction(self, statement_id, transaction_id, lock=False):
        query = select(TransactionRecord).where(TransactionRecord.statement_id == statement_id, TransactionRecord.transaction_id == transaction_id)
        if lock:
            query = query.with_for_update()
        record = self.session.scalar(query)
        if record is None:
            raise StatementNotFoundError(code="TRANSACTION_NOT_FOUND", message="Transaction not found in this statement.")
        return record

    def history(self, statement_id, transaction_id):
        self.transaction(statement_id, transaction_id)
        return [CorrectionResponse.model_validate(r) for r in self.session.scalars(select(CorrectionRecord).where(CorrectionRecord.statement_id == statement_id, CorrectionRecord.transaction_id == transaction_id).order_by(CorrectionRecord.created_at, CorrectionRecord.event_id)).all()]

    def correct(self, statement_id, transaction_id, request):
        try:
            record = self.transaction(statement_id, transaction_id, lock=True)
            old = record.category or "unknown_review_needed"
            validate_correction(old, request)
            fields = ["category", "classification_method", "confidence", "classification_reason", "classification_caveat", "classification_rule_version"]
            event = CorrectionRecord(event_id=uuid4(), statement_id=statement_id, transaction_id=transaction_id, actor="local_developer", old_category=old, new_category=request.category, reason=request.reason.strip(), previous_classification={f:getattr(record, f) for f in fields})
            self.session.add(event)
            record.category = request.category
            record.classification_method = "human_review"
            record.confidence = "unknown"
            record.classification_reason = request.reason.strip()
            record.classification_caveat = "Local analyst candidate correction; purpose remains unverified. See append-only history."
            record.classification_rule_version = "local-correction-1.0.0"
            self.session.flush()
            response = CorrectionResponse.model_validate(event)
            self.session.commit()
            return response
        except Exception:
            self.session.rollback()
            raise

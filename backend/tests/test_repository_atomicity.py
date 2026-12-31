"""Optional synthetic PostgreSQL integration coverage for import rollback."""

from __future__ import annotations

import os
import sys
import time
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

from sqlalchemy.exc import IntegrityError

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.domain.enums import Direction, ReconciliationStatus, StatementStatus  # noqa: E402
from app.domain.models import StatementDraft, TransactionDraft  # noqa: E402
from app.repositories.database import get_session_factory  # noqa: E402
from app.repositories.models import StatementRecord  # noqa: E402
from app.repositories.statement_repo import StatementRepository  # noqa: E402


@unittest.skipUnless(os.environ.get("DATABASE_URL"), "DATABASE_URL is required for PostgreSQL rollback coverage")
class RepositoryAtomicityTests(unittest.TestCase):
    def test_failed_transaction_insert_rolls_back_statement(self) -> None:
        statement_id = uuid4()
        txn = TransactionDraft(
            transaction_id=uuid4(),
            statement_id=statement_id,
            source_row_number=2,
            transaction_date=date(2026, 1, 1),
            value_date=None,
            amount=Decimal("100.00"),
            direction=Direction.CREDIT,
            balance=None,
            currency="INR",
            raw_narration="SYNTH/ROLLBACK-CHECK",
            transform_version="1.0.0",
        )
        draft = StatementDraft(
            statement_id=statement_id,
            source_filename="synthetic-rollback.csv",
            input_format="csv",
            mapping_id="synthetic_in_standard",
            mapping_version="1.0.0",
            schema_version="1.0.0",
            status=StatementStatus.ACCEPTED,
            currency="INR",
            observed_start=date(2026, 1, 1),
            observed_end=date(2026, 1, 1),
            raw_row_count=0,
            parsed_row_count=0,
            invalid_row_count=0,
            reconciliation_status=ReconciliationStatus.UNAVAILABLE,
            source_rows=(),
            transactions=(txn,),
            issues=(),
        )

        session = get_session_factory()()
        try:
            with self.assertRaises(IntegrityError):
                StatementRepository(session).persist_statement(
                    draft,
                    deadline_monotonic=time.monotonic() + 10,
                )
            self.assertIsNone(session.get(StatementRecord, statement_id))
        finally:
            session.close()


if __name__ == "__main__":
    unittest.main()

"""Opt-in append-only audit enforcement check using a fresh synthetic import."""
import os
import unittest
from pathlib import Path
import httpx
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from app.repositories.database import get_engine

@unittest.skipUnless(os.environ.get("RUN_DB_TESTS") == "1", "Set RUN_DB_TESTS=1 for the synthetic PostgreSQL audit check")
class CorrectionAuditDatabaseTests(unittest.TestCase):
    def test_database_rejects_audit_update_and_delete(self):
        with httpx.Client(base_url=os.environ.get("API_BASE_URL", "http://127.0.0.1:8001"), timeout=30) as client:
            fixture = Path(__file__).parent / "fixtures" / "clean_statement.csv"
            response = client.post("/api/v1/statements", files={"file":("synthetic-audit-immutability.csv", fixture.read_bytes(), "text/csv")}, data={"mapping_id":"synthetic_in_standard", "mapping_version":"1.0.0"})
            self.assertEqual(response.status_code,201)
            sid = response.json()["statement_id"]
            row = client.get(f"/api/v1/statements/{sid}/transactions").json()["items"][0]
            endpoint = f"/api/v1/statements/{sid}/transactions/{row['transaction_id']}/corrections"
            event = client.post(endpoint,json={"expected_category":row["category"] or "unknown_review_needed", "category":"refund_reversal_candidate", "reason":"Synthetic immutable audit verification"})
            self.assertEqual(event.status_code,201)
            event_id = event.json()["event_id"]
            for query in ("UPDATE classification_corrections SET reason = 'synthetic mutation' WHERE event_id = :id", "DELETE FROM classification_corrections WHERE event_id = :id"):
                with self.assertRaises(DBAPIError):
                    with get_engine().begin() as connection:
                        connection.execute(text(query), {"id":event_id})
            history = client.get(endpoint).json()
            self.assertEqual(len(history),1)
            self.assertEqual(history[0]["reason"],"Synthetic immutable audit verification")

"""Live HTTP/API integration tests for the FastAPI + PostgreSQL 18 walking skeleton.

Target server URL is read from ``API_BASE_URL`` (default: ``http://127.0.0.1:8000``).
Run against a live stack started with ``docker compose up --build``:

    python backend/tests/test_api_integration.py -v
    # or:
    pytest backend/tests/test_api_integration.py -v

If the target server is unreachable (e.g. Docker Desktop is offline), tests are
skipped explicitly with the connection reason.
"""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from uuid import uuid4

import httpx

TESTS_ROOT = Path(__file__).resolve().parent
BACKEND_ROOT = TESTS_ROOT.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from tests.expectations import (  # noqa: E402
    CLEAN_STATEMENT_EXPECTATION,
    EXPECTED_FORMULA,
    EXPECTED_HEADERS,
    EXPECTED_TRANSFER_CAVEAT,
    ISSUE_BEARING_EXPECTATION,
    MAPPING_ID,
    MAPPING_VERSION,
)
from tests.helpers import (  # noqa: E402
    assert_money_values_are_decimal_strings,
    generate_oversized_csv_bytes,
    generate_too_many_rows_csv_bytes,
    load_fixture_bytes,
)

API_BASE_URL = os.environ.get("API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
REQUEST_TIMEOUT = float(os.environ.get("API_TEST_TIMEOUT_SECONDS", "30"))


def _server_reachable() -> tuple[bool, str]:
    try:
        resp = httpx.get(f"{API_BASE_URL}/health", timeout=3.0)
        if resp.status_code == 200:
            return True, ""
        return False, f"GET /health returned HTTP {resp.status_code}"
    except httpx.HTTPError as exc:
        return False, f"API not reachable at {API_BASE_URL}: {exc}"


def _upload_csv(
    client: httpx.Client,
    content: bytes,
    *,
    filename: str = "synthetic.csv",
    content_type: str = "text/csv",
    mapping_id: str = MAPPING_ID,
    mapping_version: str = MAPPING_VERSION,
) -> httpx.Response:
    return client.post(
        "/api/v1/statements",
        files={"file": (filename, content, content_type)},
        data={"mapping_id": mapping_id, "mapping_version": mapping_version},
    )


class LiveLedgerApiIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        reachable, reason = _server_reachable()
        if not reachable:
            raise unittest.SkipTest(reason)
        cls.client = httpx.Client(base_url=API_BASE_URL, timeout=REQUEST_TIMEOUT)

    @classmethod
    def tearDownClass(cls) -> None:
        client = getattr(cls, "client", None)
        if client is not None:
            client.close()

    def _assert_problem_response(
        self,
        resp: httpx.Response,
        expected_status: int,
        expected_code: str | None = None,
    ) -> dict:
        self.assertEqual(resp.status_code, expected_status, resp.text)
        body = resp.json()
        for key in ("code", "message", "field", "source_row_number", "request_id"):
            self.assertIn(key, body)
        self.assertEqual(resp.headers.get("X-Request-ID"), body["request_id"])
        if expected_code is not None:
            self.assertEqual(body["code"], expected_code)
        return body

    # ------------------------------------------------------------------
    # Health, readiness, and OpenAPI
    # ------------------------------------------------------------------
    def test_health_ready_and_openapi(self) -> None:
        health = self.client.get("/health")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.json(), {"status": "ok"})
        self.assertTrue(health.headers.get("X-Request-ID"))

        ready = self.client.get("/ready")
        self.assertEqual(ready.status_code, 200, ready.text)
        self.assertEqual(ready.json(), {"status": "ready", "database": "ok"})

        openapi = self.client.get("/openapi.json")
        self.assertEqual(openapi.status_code, 200)
        paths = openapi.json()["paths"]
        for expected_path in (
            "/health",
            "/ready",
            "/api/v1/statements",
            "/api/v1/statements/{statement_id}",
            "/api/v1/statements/{statement_id}/transactions",
            "/api/v1/statements/{statement_id}/issues",
            "/api/v1/statements/{statement_id}/monthly-summary",
        ):
            self.assertIn(expected_path, paths)

    # ------------------------------------------------------------------
    # Clean statement end-to-end
    # ------------------------------------------------------------------
    def test_clean_statement_upload_read_and_reupload_isolation(self) -> None:
        raw = load_fixture_bytes("clean_statement.csv")
        exp = CLEAN_STATEMENT_EXPECTATION

        upload = _upload_csv(self.client, raw, filename="clean_statement.csv")
        self.assertEqual(upload.status_code, 201, upload.text)
        stmt = upload.json()
        statement_id = stmt["statement_id"]
        self.assertEqual(stmt["status"], exp["status"])
        self.assertEqual(stmt["reconciliation_status"], exp["reconciliation_status"])
        self.assertEqual(stmt["currency"], exp["currency"])
        self.assertEqual(stmt["observed_start"], exp["observed_start"])
        self.assertEqual(stmt["observed_end"], exp["observed_end"])
        self.assertEqual(stmt["raw_row_count"], exp["raw_row_count"])
        self.assertEqual(stmt["parsed_row_count"], exp["parsed_row_count"])
        self.assertEqual(stmt["invalid_row_count"], exp["invalid_row_count"])
        self.assertEqual(stmt["issue_counts"], exp["issue_counts"])

        # GET /statements/{id} matches POST payload
        detail = self.client.get(f"/api/v1/statements/{statement_id}")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.json(), stmt)
        listing = self.client.get('/api/v1/statements?limit=100').json()
        self.assertIn(statement_id, [item['statement_id'] for item in listing['items']])
        source = self.client.get(f'/api/v1/statements/{statement_id}/source-rows/2')
        self.assertEqual(source.status_code, 200)
        self.assertEqual(source.json()['row_number'], 2)
        self.assertTrue(source.json()['raw_cells'])

        # GET /transactions preserves raw header/cell order and decimal-string money
        txns_resp = self.client.get(f"/api/v1/statements/{statement_id}/transactions")
        self.assertEqual(txns_resp.status_code, 200)
        txns_body = txns_resp.json()
        assert_money_values_are_decimal_strings(txns_body)
        self.assertEqual(txns_body["total"], exp["parsed_row_count"])
        self.assertEqual([item["source_row_number"] for item in txns_body["items"]], [2, 3, 4, 5, 6, 7])
        row3 = txns_body["items"][1]
        self.assertEqual([c["header"] for c in row3["raw_cells"]], list(EXPECTED_HEADERS))
        self.assertEqual([c["column_index"] for c in row3["raw_cells"]], list(range(len(EXPECTED_HEADERS))))
        self.assertEqual(row3["raw_narration"], exp["quoted_comma_narration"])
        self.assertEqual(row3["issue_ids"], [])

        # GET /issues is empty
        issues_resp = self.client.get(f"/api/v1/statements/{statement_id}/issues")
        self.assertEqual(issues_resp.status_code, 200)
        self.assertEqual(issues_resp.json()["total"], 0)
        self.assertEqual(issues_resp.json()["items"], [])

        # GET /monthly-summary matches hand-calculated totals and strict JSON decimal strings
        summary_resp = self.client.get(f"/api/v1/statements/{statement_id}/monthly-summary")
        self.assertEqual(summary_resp.status_code, 200)
        summary = summary_resp.json()
        assert_money_values_are_decimal_strings(summary)
        self.assertEqual(summary["metric_version"], "1.0.0")
        self.assertEqual(summary["reconciliation_status"], "reconciled")
        self.assertEqual(summary["transfer_treatment_caveat"], EXPECTED_TRANSFER_CAVEAT)
        self.assertEqual(summary["invalid_row_count"], 0)
        self.assertEqual(summary["statement_issue_ids"], [])

        row_by_txn_id = {item["transaction_id"]: item["source_row_number"] for item in txns_body["items"]}
        months_by_key = {m["month"]: m for m in summary["months"]}
        self.assertEqual(sorted(months_by_key.keys()), ["2026-01", "2026-02"])
        for month_key, exp_m in exp["months"].items():
            m = months_by_key[month_key]
            self.assertEqual(m["status"], exp_m["status"])
            self.assertEqual(m["total_credits"], exp_m["total_credits"])
            self.assertEqual(m["total_debits"], exp_m["total_debits"])
            self.assertEqual(m["net_cash_flow"], exp_m["net_cash_flow"])
            self.assertEqual(m["formula"], EXPECTED_FORMULA)
            self.assertEqual(m["usable_row_count"], exp_m["usable_row_count"])
            self.assertEqual(m["excluded_row_count"], exp_m["excluded_row_count"])
            self.assertEqual(m["coverage_start"], exp_m["coverage_start"])
            self.assertEqual(m["coverage_end"], exp_m["coverage_end"])
            self.assertEqual(
                tuple(row_by_txn_id[tid] for tid in m["evidence_transaction_ids"]),
                exp_m["evidence_source_rows"],
            )
            self.assertEqual(m["excluded_transaction_ids"], [])
            self.assertEqual(m["issue_ids"], [])
            self.assertIn(EXPECTED_TRANSFER_CAVEAT, m["caveats"])

        # Re-upload creates a distinct statement_id
        reupload = _upload_csv(self.client, raw, filename="clean_statement.csv")
        self.assertEqual(reupload.status_code, 201)
        self.assertNotEqual(reupload.json()["statement_id"], statement_id)

    # ------------------------------------------------------------------
    # Issue-bearing statement end-to-end
    # ------------------------------------------------------------------
    def test_issue_bearing_statement_preserves_valid_rows_and_links_issues(self) -> None:
        raw = load_fixture_bytes("issue_bearing_statement.csv")
        exp = ISSUE_BEARING_EXPECTATION

        upload = _upload_csv(self.client, raw, filename="issue_bearing_statement.csv")
        self.assertEqual(upload.status_code, 201, upload.text)
        stmt = upload.json()
        statement_id = stmt["statement_id"]
        self.assertEqual(stmt["status"], exp["status"])
        self.assertEqual(stmt["reconciliation_status"], exp["reconciliation_status"])
        self.assertEqual(stmt["raw_row_count"], exp["raw_row_count"])
        self.assertEqual(stmt["parsed_row_count"], exp["parsed_row_count"])
        self.assertEqual(stmt["invalid_row_count"], exp["invalid_row_count"])
        self.assertEqual(stmt["issue_counts"], exp["issue_counts"])

        issues_resp = self.client.get(f"/api/v1/statements/{statement_id}/issues", params={"limit": 100})
        self.assertEqual(issues_resp.status_code, 200)
        issues_body = issues_resp.json()
        self.assertEqual(issues_body["total"], exp["issue_counts"]["total"])
        actual_issues = sorted(
            (i["source_row_number"], i["severity"], i["code"], i["field"])
            for i in issues_body["items"]
        )
        self.assertEqual(actual_issues, sorted(exp["expected_issues"]))

        # Filtering issues by severity and code
        err_only = self.client.get(
            f"/api/v1/statements/{statement_id}/issues",
            params={"severity": "error"},
        )
        self.assertEqual(err_only.status_code, 200)
        self.assertEqual(err_only.json()["total"], exp["issue_counts"]["error"])

        dup_only = self.client.get(
            f"/api/v1/statements/{statement_id}/issues",
            params={"code": "DUPLICATE_LOOKING_ROW"},
        )
        self.assertEqual(dup_only.status_code, 200)
        self.assertEqual(dup_only.json()["total"], 1)
        self.assertEqual(dup_only.json()["items"][0]["source_row_number"], 7)

        # Valid rows persisted beside invalid rows, with issue_ids linked
        txns_resp = self.client.get(f"/api/v1/statements/{statement_id}/transactions")
        self.assertEqual(txns_resp.status_code, 200)
        txns_body = txns_resp.json()
        assert_money_values_are_decimal_strings(txns_body)
        self.assertEqual(txns_body["total"], exp["parsed_row_count"])
        txn_by_row = {t["source_row_number"]: t for t in txns_body["items"]}
        for invalid_row in exp["invalid_source_rows"]:
            self.assertNotIn(invalid_row, txn_by_row)
        self.assertIn(6, txn_by_row)
        self.assertIn(7, txn_by_row)
        self.assertEqual(len(txn_by_row[7]["issue_ids"]), 2)  # DUPLICATE_LOOKING_ROW + BALANCE_MISMATCH

        # Pagination & filtering on transactions
        page = self.client.get(
            f"/api/v1/statements/{statement_id}/transactions",
            params={"limit": 2, "offset": 1},
        )
        self.assertEqual(page.status_code, 200)
        self.assertEqual(page.json()["total"], exp["parsed_row_count"])
        self.assertEqual(len(page.json()["items"]), 2)

        only_unknown = self.client.get(
            f"/api/v1/statements/{statement_id}/transactions",
            params={"direction": "unknown"},
        )
        self.assertEqual(only_unknown.status_code, 200)
        self.assertEqual(only_unknown.json()["total"], 1)
        self.assertEqual(only_unknown.json()["items"][0]["source_row_number"], 9)

        bad_date_range = self.client.get(
            f"/api/v1/statements/{statement_id}/transactions",
            params={"date_from": "2026-02-01", "date_to": "2026-01-01"},
        )
        self._assert_problem_response(bad_date_range, 422, "INVALID_FILTER")

        # Monthly summary matches hand-calculated totals and links statement + tx issues
        summary_resp = self.client.get(f"/api/v1/statements/{statement_id}/monthly-summary")
        self.assertEqual(summary_resp.status_code, 200)
        summary = summary_resp.json()
        assert_money_values_are_decimal_strings(summary)
        self.assertEqual(summary["reconciliation_status"], "mismatch_detected")
        self.assertEqual(summary["invalid_row_count"], 3)
        self.assertEqual(len(summary["statement_issue_ids"]), 3)
        jan = summary["months"][0]
        exp_jan = exp["months"]["2026-01"]
        self.assertEqual(jan["total_credits"], exp_jan["total_credits"])
        self.assertEqual(jan["total_debits"], exp_jan["total_debits"])
        self.assertEqual(jan["net_cash_flow"], exp_jan["net_cash_flow"])
        self.assertEqual(jan["usable_row_count"], exp_jan["usable_row_count"])
        self.assertEqual(jan["excluded_row_count"], exp_jan["excluded_row_count"])
        self.assertEqual(len(jan["issue_ids"]), 8)

    # ------------------------------------------------------------------
    # Error statuses and caps
    # ------------------------------------------------------------------
    def test_not_found_returns_404_problem_response(self) -> None:
        missing_id = str(uuid4())
        for suffix in ("", "/transactions", "/issues", "/monthly-summary"):
            resp = self.client.get(f"/api/v1/statements/{missing_id}{suffix}")
            self._assert_problem_response(resp, 404, "STATEMENT_NOT_FOUND")

    def test_unsupported_media_type_returns_415(self) -> None:
        raw = load_fixture_bytes("clean_statement.csv")
        resp = _upload_csv(self.client, raw, content_type="application/json")
        self._assert_problem_response(resp, 415, "UNSUPPORTED_MEDIA_TYPE")

    def test_file_level_validation_errors_return_422(self) -> None:
        cases = (
            ("missing_required_header.csv", "MAPPING_ERROR"),
            ("duplicate_headers.csv", "MAPPING_ERROR"),
            ("unnamed_header.csv", "MAPPING_ERROR"),
            ("empty_file.csv", "EMPTY_FILE"),
        )
        for filename, expected_code in cases:
            with self.subTest(filename=filename):
                resp = _upload_csv(self.client, load_fixture_bytes(filename), filename=filename)
                self._assert_problem_response(resp, 422, expected_code)

        bad_utf8 = _upload_csv(
            self.client,
            b"transaction_date,amount,direction,narration\n2026-01-01,10.00,CR,\xff\xfe\n",
        )
        self._assert_problem_response(bad_utf8, 422, "INVALID_ENCODING")

        bad_mapping = _upload_csv(
            self.client,
            load_fixture_bytes("clean_statement.csv"),
            mapping_id="unknown_mapping",
        )
        self._assert_problem_response(bad_mapping, 422, "MAPPING_ERROR")

    def test_upload_byte_cap_returns_413(self) -> None:
        oversized = generate_oversized_csv_bytes()
        resp = _upload_csv(self.client, oversized, filename="oversized.csv")
        self._assert_problem_response(resp, 413, "PAYLOAD_TOO_LARGE")

    def test_category_correction_audit_and_stale_update(self) -> None:
        upload = _upload_csv(self.client, load_fixture_bytes("clean_statement.csv"))
        sid = upload.json()["statement_id"]
        base = f"/api/v1/statements/{sid}"
        before = self.client.get(base + "/transactions").json()["items"][0]
        gross = self.client.get(base + "/monthly-summary").json()
        path = base + f"/transactions/{before['transaction_id']}/corrections"
        body = {"expected_category": before["category"] or "unknown_review_needed", "category": "refund_reversal_candidate", "reason": "Synthetic audit test correction"}
        response = self.client.post(path, json=body)
        self.assertEqual(response.status_code, 201, response.text)
        self.assertEqual(self.client.post(path, json=body).status_code, 409)
        history = self.client.get(path).json()
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["actor"], "local_developer")
        self.assertEqual(history[0]["old_category"], body["expected_category"])
        after = self.client.get(base + "/transactions").json()["items"][0]
        for field in ("raw_cells", "amount", "balance", "direction", "raw_narration"):
            self.assertEqual(after[field], before[field])
        self.assertEqual(after["classification_method"], "human_review")
        self.assertEqual(self.client.get(base + "/monthly-summary").json(), gross)
        self.assertEqual(self.client.get(f"/api/v1/statements/{uuid4()}/transactions/{before['transaction_id']}/corrections").status_code, 404)

    def test_row_cap_returns_413(self) -> None:
        too_many_rows = generate_too_many_rows_csv_bytes()
        resp = _upload_csv(self.client, too_many_rows, filename="too_many_rows.csv")
        self._assert_problem_response(resp, 413, "ROW_LIMIT_EXCEEDED")

    def test_narration_classification_is_persisted_with_reason_and_caveat(self) -> None:
        raw = (
            "transaction_date,amount,direction,narration\n"
            "2026-03-01,25.00,DR,UPI/DR/412398712345/SWIGGY-BLR/YESB/swiggy@ybl/Food\n"
            "2026-03-02,50.00,DR,NACH RETURN-INSUFFICIENT FUNDS\n"
        ).encode("utf-8")
        upload = _upload_csv(self.client, raw, filename="synthetic_narration.csv")
        self.assertEqual(upload.status_code, 201, upload.text)

        response = self.client.get(
            f"/api/v1/statements/{upload.json()['statement_id']}/transactions"
        )
        self.assertEqual(response.status_code, 200)
        rows = response.json()["items"]
        self.assertEqual(rows[0]["raw_narration"], "UPI/DR/412398712345/SWIGGY-BLR/YESB/swiggy@ybl/Food")
        self.assertEqual(rows[0]["normalized_narration"], "UPI SWIGGY BLR FOOD")
        self.assertEqual(rows[0]["payment_rail"], "upi")
        self.assertEqual(rows[0]["counterparty"], "Swiggy")
        self.assertEqual(rows[0]["category"], "everyday_spending_candidate")
        self.assertEqual(rows[0]["classification_method"], "rule")
        self.assertEqual(rows[0]["confidence"], "medium")
        self.assertEqual(rows[0]["classification_rule_version"], "narration-rules-1.0.0+aliases-1.0.0")
        self.assertTrue(rows[0]["classification_reason"])
        self.assertTrue(rows[0]["classification_caveat"])
        self.assertEqual(rows[1]["category"], "cheque_nach_return")
        self.assertIn("not proof", rows[1]["classification_caveat"])

    def test_cash_flow_analysis_returns_evidence_backed_recurring_metrics(self) -> None:
        lines = ["transaction_date,amount,direction,narration"]
        for month in (1, 2, 3):
            lines.append(
                f"2026-{month:02d}-05,10000.00,CR,NEFT CR-SBIN0001234-ACME TECH PVT LTD-SAL OCT 26"
            )
            lines.append(
                f"2026-{month:02d}-06,2000.00,DR,ACH D-BAJAJ FINSERV-883719283"
            )
        upload = _upload_csv(
            self.client,
            ("\n".join(lines) + "\n").encode("utf-8"),
            filename="synthetic_recurring_flows.csv",
        )
        self.assertEqual(upload.status_code, 201, upload.text)

        response = self.client.get(
            f"/api/v1/statements/{upload.json()['statement_id']}/cash-flow-analysis"
        )
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(body["metric_version"], "cash-flow-indicators-1.1.0")
        metrics = {item["metric_id"]: item for item in body["metrics"]}
        self.assertEqual(metrics["recurring_monthly_income"]["value"], "10000.00")
        self.assertEqual(metrics["foir_percent"]["value"], "20.00")
        self.assertEqual(metrics["estimated_monthly_surplus"]["value"], "8000.00")
        self.assertEqual(metrics["recurring_monthly_income"]["usable_row_count"], 3)
        self.assertEqual(len(body["recurring_flows"]), 2)
        self.assertEqual(body["income_by_month"][0]["recurring_income"], "10000.00")


if __name__ == "__main__":
    unittest.main()

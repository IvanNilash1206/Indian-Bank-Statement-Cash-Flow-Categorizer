"""Shared helpers and synthetic payload generators for QA tests."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"
MONEY_KEYS = frozenset({"amount", "balance", "total_credits", "total_debits", "net_cash_flow"})
UNSIGNED_MONEY_RE = re.compile(r"^\d+\.\d{2}$")
SIGNED_MONEY_RE = re.compile(r"^-?\d+\.\d{2}$")

MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MiB
MAX_DATA_ROWS = 50_000


def load_fixture_bytes(name: str) -> bytes:
    """Load a synthetic fixture file as exact raw bytes."""
    return (FIXTURES_DIR / name).read_bytes()


def generate_oversized_csv_bytes(target_bytes: int = MAX_UPLOAD_BYTES + 1024) -> bytes:
    """Synthesize a valid-header CSV exceeding MAX_UPLOAD_BYTES in memory."""
    header = b"transaction_date,amount,direction,narration\n"
    row = b"2026-01-01,10.00,CR,SYNTH/PADDING/SIZE-LIMIT-TEST-PAYLOAD-0000000000\n"
    chunks = [header]
    total = len(header)
    while total < target_bytes:
        chunks.append(row)
        total += len(row)
    return b"".join(chunks)


def generate_too_many_rows_csv_bytes(data_rows: int = MAX_DATA_ROWS + 1) -> bytes:
    """Synthesize a valid CSV with data_rows rows to exercise the row cap."""
    header = b"transaction_date,amount,direction,narration\n"
    row = b"2026-01-01,1.00,CR,S\n"
    return header + (row * data_rows)


def assert_money_values_are_decimal_strings(payload: Any, path: str = "$") -> None:
    """Recursively assert monetary JSON keys are never encoded as JSON numbers."""
    if isinstance(payload, dict):
        for key, value in payload.items():
            child_path = f"{path}.{key}"
            if key in MONEY_KEYS and value is not None:
                assert isinstance(value, str), (
                    f"{child_path} must be a decimal string, got {type(value).__name__}: {value!r}"
                )
                pattern = SIGNED_MONEY_RE if key in {"balance", "net_cash_flow"} else UNSIGNED_MONEY_RE
                assert pattern.match(value), (
                    f"{child_path} does not match exact 2-decimal string format: {value!r}"
                )
            else:
                assert_money_values_are_decimal_strings(value, child_path)
    elif isinstance(payload, list):
        for idx, item in enumerate(payload):
            assert_money_values_are_decimal_strings(item, f"{path}[{idx}]")

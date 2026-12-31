"""Immutable, versioned CSV mapping profiles for local synthetic ingestion."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class BalanceReconciliationRule:
    """Explicit balance reconciliation convention for a CSV mapping."""

    enabled: bool
    convention: str
    formula: str
    tolerance: Decimal


@dataclass(frozen=True)
class CsvMappingProfile:
    """Immutable column and convention specification for a supported CSV format."""

    mapping_id: str
    mapping_version: str
    schema_version: str
    transform_version: str
    rule_version: str
    metric_version: str
    currency: str
    encoding: str
    delimiter: str
    date_format: str
    date_format_label: str
    decimal_scale: int
    row_ordering: str
    required_columns: tuple[str, ...]
    optional_columns: tuple[str, ...]
    column_map: dict[str, str]
    direction_tokens: dict[str, str]
    allow_duplicate_headers: bool
    allow_unnamed_headers: bool
    balance_reconciliation: BalanceReconciliationRule


SYNTHETIC_IN_STANDARD_V1 = CsvMappingProfile(
    mapping_id="synthetic_in_standard",
    mapping_version="1.0.0",
    schema_version="1.1.0",
    transform_version="1.0.0",
    rule_version="1.0.0",
    metric_version="1.0.0",
    currency="INR",
    encoding="utf-8-sig",
    delimiter=",",
    date_format="%Y-%m-%d",
    date_format_label="YYYY-MM-DD",
    decimal_scale=2,
    row_ordering="chronological",
    required_columns=("transaction_date", "amount", "direction", "narration"),
    optional_columns=("value_date", "balance", "currency"),
    column_map={
        "transaction_date": "transaction_date",
        "value_date": "value_date",
        "amount": "amount",
        "direction": "direction",
        "balance": "balance",
        "currency": "currency",
        "narration": "narration",
    },
    direction_tokens={
        "CR": "credit",
        "CREDIT": "credit",
        "DR": "debit",
        "DEBIT": "debit",
    },
    allow_duplicate_headers=False,
    allow_unnamed_headers=False,
    balance_reconciliation=BalanceReconciliationRule(
        enabled=True,
        convention="post_transaction_chronological",
        formula="expected_current_balance = previous_balance + credit_amount - debit_amount",
        tolerance=Decimal("0.00"),
    ),
)

_MAPPING_REGISTRY: dict[tuple[str, str], CsvMappingProfile] = {
    (SYNTHETIC_IN_STANDARD_V1.mapping_id, SYNTHETIC_IN_STANDARD_V1.mapping_version): (
        SYNTHETIC_IN_STANDARD_V1
    ),
}


def get_mapping_profile(mapping_id: str, mapping_version: str) -> CsvMappingProfile | None:
    """Lookup an immutable mapping profile by exact identifier and version."""
    return _MAPPING_REGISTRY.get((mapping_id, mapping_version))

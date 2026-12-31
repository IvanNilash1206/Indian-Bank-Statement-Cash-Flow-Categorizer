"""Domain enums matching the locked architecture and data model."""

from __future__ import annotations

from enum import StrEnum


class StatementStatus(StrEnum):
    ACCEPTED = "accepted"
    ACCEPTED_WITH_ISSUES = "accepted_with_issues"


class RowStatus(StrEnum):
    PARSED = "parsed"
    INVALID = "invalid"


class Direction(StrEnum):
    CREDIT = "credit"
    DEBIT = "debit"
    UNKNOWN = "unknown"


class IssueStage(StrEnum):
    INGESTION = "ingestion"
    PARSING = "parsing"
    NORMALIZATION = "normalization"
    VALIDATION = "validation"
    RECONCILIATION = "reconciliation"
    AGGREGATION = "aggregation"


class IssueSeverity(StrEnum):
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"


class ReconciliationStatus(StrEnum):
    RECONCILED = "reconciled"
    MISMATCH_DETECTED = "mismatch_detected"
    UNAVAILABLE = "unavailable"


class MetricStatus(StrEnum):
    AVAILABLE = "available"
    UNAVAILABLE = "unavailable"

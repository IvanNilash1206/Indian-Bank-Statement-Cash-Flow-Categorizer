"""Conservative rule-based narration and rail extraction for Phase 2."""

from __future__ import annotations

import re
from dataclasses import dataclass, replace

from app.domain.enums import Direction
from app.domain.models import TransactionDraft

NARRATION_RULE_VERSION = "narration-rules-1.0.0+aliases-1.0.0"


@dataclass(frozen=True)
class NarrationInterpretation:
    normalized_narration: str
    payment_rail: str
    counterparty: str | None
    category: str
    classification_method: str
    confidence: str
    reason: str
    caveat: str
    rule_version: str = NARRATION_RULE_VERSION


_RAIL_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("upi", re.compile(r"\bUPI\b", re.IGNORECASE)),
    ("neft", re.compile(r"\bNEFT\b", re.IGNORECASE)),
    ("imps", re.compile(r"\bIMPS\b", re.IGNORECASE)),
    ("ach_nach", re.compile(r"\b(?:ACH|NACH)\b", re.IGNORECASE)),
    ("atm", re.compile(r"\b(?:ATM|CASH\s+(?:WDL|WITHDRAWAL))\b", re.IGNORECASE)),
    ("cheque", re.compile(r"\b(?:CHEQUE|CHQ)\b", re.IGNORECASE)),
)

_ALIASES: tuple[tuple[str, str], ...] = (
    ("BAJAJ FINSERV", "Bajaj Finserv"),
    ("BAJAJ FINANCE", "Bajaj Finance"),
    ("SWIGGY", "Swiggy"),
    ("ZOMATO", "Zomato"),
    ("FLIPKART", "Flipkart"),
    ("AMAZON", "Amazon"),
    ("UBER", "Uber"),
    ("AIRTEL", "Airtel"),
    ("BESCOM", "BESCOM"),
    ("DREAM11", "Dream11"),
)

_BANK_CODES = frozenset(
    {"YESB", "HDFC", "ICIC", "SBIN", "UTIB", "KKBK", "INDB", "PUNB", "BARB"}
)
_REFERENCE_RE = re.compile(r"\b(?:[A-Z]{2,5}\d{8,}|\d{8,})\b", re.IGNORECASE)
_IFSC_RE = re.compile(r"\b[A-Z]{4}0[A-Z0-9]{6}\b", re.IGNORECASE)
_UPI_HANDLE_RE = re.compile(r"\b[A-Z0-9._-]+@[A-Z0-9.-]+\b", re.IGNORECASE)
_MASKED_ACCOUNT_RE = re.compile(r"\b(?:X{2,}|\*{2,})[A-Z0-9]{2,}\b", re.IGNORECASE)
_TIME_RE = re.compile(r"\b\d{1,2}:\d{2}(?::\d{2})?\b")
_DIRECTION_RE = re.compile(r"\b(?:CR|DR|CREDIT|DEBIT|CRDT|DB)\b")
_IDENTIFIER_LABEL_RE = re.compile(r"\b(?:UTR|RRN|REF|REFERENCE|TXN|IFSC)\b")
_RAIL_PREFIX_RE = re.compile(r"^(?:UPI|NEFT|IMPS|ACH|NACH|ATM|CHQ|CHEQUE)(?:\s|$)")
_GENERIC_PART_RE = re.compile(
    r"\b(?:RETURN(?:ED)?|BOUNCE|BOUNCED|SALARY|PAYROLL|CREDIT|DEBIT|TRANSFER|"
    r"INSUFFICIENT|FUNDS|PAYMENT|PURCHASE|REFUND|REVERSAL)\b"
)


def _extract_rail(raw: str) -> str:
    for rail, pattern in _RAIL_RULES:
        if pattern.search(raw):
            return rail
    return "unknown"


def _clean_text(raw: str) -> str:
    text = raw.upper()
    for pattern in (_UPI_HANDLE_RE, _IFSC_RE, _MASKED_ACCOUNT_RE, _REFERENCE_RE, _TIME_RE):
        text = pattern.sub(" ", text)
    text = _DIRECTION_RE.sub(" ", text)
    text = _IDENTIFIER_LABEL_RE.sub(" ", text)
    text = re.sub(r"[/|,_;:\-]+", " ", text)
    words = [word for word in text.split() if word not in _BANK_CODES]
    return " ".join(words)


def _title_counterparty(value: str) -> str:
    words = value.strip().split()
    acronym_map = {"PVT": "Pvt", "LTD": "Ltd", "LLP": "LLP", "BLR": "BLR"}
    return " ".join(acronym_map.get(word, word.title()) for word in words)


def _extract_counterparty(raw: str, rail: str) -> str | None:
    upper = raw.upper()
    for alias, display in _ALIASES:
        if re.search(rf"(?<![A-Z0-9]){re.escape(alias)}(?![A-Z0-9])", upper):
            return display

    separator = r"[/|]" if rail in {"upi", "imps"} else r"[/|\-]"
    for part in re.split(separator, upper):
        candidate = _clean_text(part)
        if not candidate or len(candidate) > 64:
            continue
        if _RAIL_PREFIX_RE.match(candidate):
            continue
        if candidate in {"P2A", "P2P", "A2A", "A2P", "D", "C"}:
            continue
        if _GENERIC_PART_RE.search(candidate):
            continue
        if not re.search(r"[A-Z]", candidate):
            continue
        return _title_counterparty(candidate)
    return None


def _classify(raw: str, rail: str, direction: Direction, counterparty: str | None) -> tuple[str, str, str, str]:
    text = raw.upper()
    has_return = bool(re.search(r"\b(?:RETURN(?:ED)?|BOUNCE|BOUNCED|DISHONOU?R(?:ED)?)\b", text))

    if has_return and rail in {"ach_nach", "cheque"}:
        return (
            "cheque_nach_return",
            "high",
            "Narration contains an explicit cheque or ACH/NACH return marker.",
            "Return wording is a review signal, not proof of cause or borrower behavior.",
        )
    if rail == "atm":
        return (
            "atm_cash_withdrawal",
            "high",
            "Narration contains an ATM or cash-withdrawal marker.",
            "The marker identifies a cash withdrawal; the use of cash is unknown.",
        )
    if re.search(r"\b(?:REFUND|REVERSAL|REVERSED|CHARGEBACK)\b", text):
        return (
            "refund_reversal_candidate",
            "medium",
            "Narration contains refund or reversal wording.",
            "Narration wording does not establish which original transaction was reversed.",
        )
    if re.search(r"\b(?:SELF\s+TRANSFER|OWN\s+ACCOUNT|INTERNAL\s+TRANSFER)\b", text):
        return (
            "internal_self_transfer_candidate",
            "medium",
            "Narration contains an explicit self or internal transfer clue.",
            "Narration alone does not establish common account ownership.",
        )
    if direction == Direction.CREDIT and re.search(r"\b(?:LOAN\s+DISBURS(?:AL|ED)|LOAN\s+PROCEEDS)\b", text):
        return (
            "loan_proceeds_candidate",
            "medium",
            "Credit narration contains explicit loan-disbursement wording.",
            "This is a narration-based candidate and must not be counted as earned income.",
        )
    if direction == Direction.CREDIT and re.search(r"\b(?:SALARY|SAL|PAYROLL|WAGES?|PAY\s*OUT)\b", text):
        return (
            "earned_income_candidate",
            "medium",
            "Credit narration contains salary, payroll, wage, or payout wording.",
            "A single narration clue does not establish earned or recurring income.",
        )
    if direction == Direction.DEBIT and re.search(r"\b(?:BETTING|GAMBLING|DREAM11|RUMMY|1XBET)\b", text):
        return (
            "betting_gambling_candidate",
            "medium",
            "Debit narration contains a betting or gaming keyword or alias.",
            "This narration match is not proof of gambling behavior or a lending decision signal.",
        )
    if direction == Direction.DEBIT and (
        re.search(r"\b(?:EMI|LOAN\s+REPAYMENT|LOAN\s+PAYMENT)\b", text)
        or counterparty in {"Bajaj Finserv", "Bajaj Finance"}
    ):
        return (
            "existing_debt_repayment_candidate",
            "medium",
            "Debit narration contains an EMI/loan marker or a curated lender alias.",
            "The counterparty and payment purpose are clues and require review.",
        )
    if direction == Direction.DEBIT and re.search(r"\b(?:RENT|HOUSE\s+RENT|LEASE)\b", text):
        return (
            "rent_housing_candidate",
            "medium",
            "Debit narration contains rent or lease wording.",
            "Narration wording does not verify a housing obligation.",
        )
    if direction == Direction.DEBIT and re.search(r"\b(?:ELECTRICITY|UTILITY|BESCOM|AIRTEL|JIO)\b", text):
        return (
            "utilities_candidate",
            "medium",
            "Debit narration contains a utility term or curated provider alias.",
            "A provider clue does not verify that the payment is an essential household cost.",
        )
    if direction == Direction.DEBIT and re.search(r"\b(?:SUPPLIER|WHOLESALE|RAW\s+MATERIAL)\b", text):
        return (
            "business_supplier_candidate",
            "medium",
            "Debit narration contains a supplier or wholesale clue.",
            "Narration wording does not verify business purpose.",
        )
    if direction == Direction.DEBIT and re.search(r"\b(?:SIP|MUTUAL\s+FUND|INVESTMENT|FIXED\s+DEPOSIT)\b", text):
        return (
            "investment_savings_transfer_candidate",
            "medium",
            "Debit narration contains an investment or savings clue.",
            "Narration wording does not verify destination ownership or investment purpose.",
        )
    if direction == Direction.DEBIT and counterparty in {"Swiggy", "Zomato", "Flipkart", "Amazon", "Uber"}:
        return (
            "everyday_spending_candidate",
            "medium",
            f"Debit narration matched the curated {counterparty} alias.",
            "The merchant clue does not prove the goods or services purchased.",
        )

    return (
        "unknown_review_needed",
        "unknown",
        "No supported deterministic category rule matched this narration and direction.",
        "Keep the transaction review-needed; do not infer purpose from a weak narration clue.",
    )


def interpret_narration(raw_narration: str | None, direction: Direction) -> NarrationInterpretation:
    """Extract conservative clues while keeping raw narration untouched elsewhere."""
    raw = raw_narration or ""
    rail = _extract_rail(raw)
    counterparty = _extract_counterparty(raw, rail)
    category, confidence, reason, caveat = _classify(raw, rail, direction, counterparty)
    return NarrationInterpretation(
        normalized_narration=_clean_text(raw),
        payment_rail=rail,
        counterparty=counterparty,
        category=category,
        classification_method="none" if category == "unknown_review_needed" else "rule",
        confidence=confidence,
        reason=reason,
        caveat=caveat,
    )


def apply_narration_rules(transaction: TransactionDraft) -> TransactionDraft:
    """Return a transaction enriched with versioned, deterministic clues."""
    result = interpret_narration(transaction.raw_narration, transaction.direction)
    return replace(
        transaction,
        normalized_narration=result.normalized_narration,
        payment_rail=result.payment_rail,
        counterparty=result.counterparty,
        category=result.category,
        classification_method=result.classification_method,
        confidence=result.confidence,
        classification_reason=result.reason,
        classification_caveat=result.caveat,
        classification_rule_version=result.rule_version,
    )

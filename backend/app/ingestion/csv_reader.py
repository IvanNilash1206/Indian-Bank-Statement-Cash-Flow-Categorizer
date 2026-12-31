"""CSV decoding, header validation, and raw source-row capture."""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass

from app.config.mappings import CsvMappingProfile
from app.domain.errors import (
    FileValidationError,
    PayloadTooLargeError,
    remaining_deadline_seconds,
)
from app.domain.models import ParsedSourceRow, RawCell


@dataclass(frozen=True)
class CsvParseResult:
    """Header metadata and ordered physical data rows captured from CSV."""

    headers: tuple[str, ...]
    rows: tuple[ParsedSourceRow, ...]


def parse_csv_bytes(
    content: bytes,
    mapping: CsvMappingProfile,
    *,
    max_data_rows: int,
    deadline_monotonic: float,
) -> CsvParseResult:
    """Decode raw CSV bytes and capture ordered source rows without mutating text."""
    remaining_deadline_seconds(deadline_monotonic)

    if not content:
        raise FileValidationError(
            code="EMPTY_FILE",
            message="Uploaded CSV file is empty.",
        )

    if b"\x00" in content:
        raise FileValidationError(
            code="INVALID_CSV_STRUCTURE",
            message="Uploaded file contains NUL bytes and cannot be parsed as CSV.",
        )

    try:
        decoded = content.decode(mapping.encoding)
    except UnicodeDecodeError as exc:
        raise FileValidationError(
            code="INVALID_ENCODING",
            message=f"Uploaded file is not valid {mapping.encoding} text.",
        ) from exc

    remaining_deadline_seconds(deadline_monotonic)

    stream = io.StringIO(decoded, newline="")
    reader = csv.reader(stream, delimiter=mapping.delimiter, strict=True)

    try:
        raw_headers = next(reader)
    except StopIteration as exc:
        raise FileValidationError(
            code="EMPTY_FILE",
            message="Uploaded CSV file has no header row.",
        ) from exc
    except csv.Error as exc:
        raise FileValidationError(
            code="INVALID_CSV_STRUCTURE",
            message="CSV header row could not be parsed.",
            source_row_number=1,
        ) from exc

    remaining_deadline_seconds(deadline_monotonic)

    if not raw_headers or all(h.strip() == "" for h in raw_headers):
        raise FileValidationError(
            code="MISSING_HEADERS",
            message="CSV header row is empty.",
        )

    # Validate header policy without altering retained raw headers.
    matched_headers: list[str] = []
    seen_headers: set[str] = set()
    for idx, raw_header in enumerate(raw_headers):
        match_key = raw_header.strip()
        if not match_key and not mapping.allow_unnamed_headers:
            raise FileValidationError(
                code="MAPPING_ERROR",
                message=f"Unnamed CSV header at column index {idx}.",
                field=f"column_{idx}",
            )
        if match_key in seen_headers and not mapping.allow_duplicate_headers:
            raise FileValidationError(
                code="MAPPING_ERROR",
                message="Duplicate CSV header detected.",
                field=match_key,
            )
        seen_headers.add(match_key)
        matched_headers.append(match_key)

    header_to_index: dict[str, int] = {h: idx for idx, h in enumerate(matched_headers)}

    missing_required = [
        col for col in mapping.required_columns if col not in header_to_index
    ]
    if missing_required:
        raise FileValidationError(
            code="MAPPING_ERROR",
            message=f"Missing required CSV column(s): {', '.join(missing_required)}.",
            field=missing_required[0],
        )

    parsed_rows: list[ParsedSourceRow] = []
    # Track physical starting line numbers using reader.line_num so quoted
    # multiline headers/cells and blank lines do not shift source row identity.
    next_line_number = reader.line_num + 1
    data_row_count = 0

    try:
        while True:
            remaining_deadline_seconds(deadline_monotonic)
            try:
                raw_row = next(reader)
            except StopIteration:
                break

            physical_row_number = next_line_number
            next_line_number = reader.line_num + 1

            data_row_count += 1
            if data_row_count > max_data_rows:
                raise PayloadTooLargeError(
                    code="ROW_LIMIT_EXCEEDED",
                    message=f"CSV exceeds maximum allowed data rows ({max_data_rows}).",
                    source_row_number=physical_row_number,
                )

            # Preserve exact decoded cells present in this physical row without
            # fabricating cells for short rows or dropping extra cells on long rows.
            cells: list[RawCell] = [
                RawCell(
                    column_index=col_idx,
                    header=raw_headers[col_idx] if col_idx < len(raw_headers) else "",
                    value=cell_value,
                )
                for col_idx, cell_value in enumerate(raw_row)
            ]

            fields_by_semantic: dict[str, str | None] = {}
            for csv_col, semantic_field in mapping.column_map.items():
                col_idx = header_to_index.get(csv_col)
                if col_idx is not None and col_idx < len(raw_row):
                    fields_by_semantic[semantic_field] = raw_row[col_idx]
                else:
                    fields_by_semantic[semantic_field] = None

            parsed_rows.append(
                ParsedSourceRow(
                    row_number=physical_row_number,
                    raw_cells=tuple(cells),
                    fields_by_semantic=fields_by_semantic,
                )
            )
    except csv.Error as exc:
        raise FileValidationError(
            code="INVALID_CSV_STRUCTURE",
            message="CSV body could not be parsed.",
            source_row_number=next_line_number,
        ) from exc

    remaining_deadline_seconds(deadline_monotonic)
    return CsvParseResult(headers=tuple(raw_headers), rows=tuple(parsed_rows))

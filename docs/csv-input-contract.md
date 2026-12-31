# CSV Input Contract

## Status

CSV is the MVP input. V1 uses explicit versioned mapping profiles. Unsupported or ambiguous variants raise issues rather than triggering guesses. See [open decisions](decisions.md).

## Input boundary

The pipeline receives a statement export that was obtained through an authorized lender workflow. The project does not retrieve statements from a bank or Account Aggregator. For initial development and evaluation, inputs must be synthetic.

## Mapping responsibilities

A mapping identifies how source columns correspond to semantic fields. At minimum it must define:

- Header/column for transaction date.
- Amount representation and how credit/debit direction is determined.
- Narration/description column, if present.
- Optional value date, running balance, currency, and account/statement metadata columns.
- Date format and locale rules; numeric separators and decimal scale; source row ordering; and any bank-specific sign/balance conventions.
- Mapping identifier and version.

Mapping profiles are immutable, versioned configuration maintained with the backend. Runtime user-authored mappings are out of scope for v1. Supported amount layouts are declared by each profile; semantic fields may not be silently inferred from ambiguous headers or values.

## Source preservation

Blank physical data records are retained with empty raw cell lists and normalization issues; they count toward the row cap. Quoted multiline cells remain one record identified by its starting physical line.


For every physical data row, preserve its row number and exact decoded source cell strings in original column order, along with original headers. Preserve the exact narration string. A parsed transaction should link back to this raw row. A row that cannot be normalized still remains represented in the import result and is linked to parse/validation issues. V1 does not retain byte-for-byte CSV quoting or line endings.

Header normalization used for matching must not modify retained raw headers. If the input contains duplicate headers or unnamed columns, behavior must be explicit in the mapping policy.

## Parsing rules

- Do not silently guess ambiguous dates such as `04/05/2026`; require an explicit date format/locale when ambiguity exists.
- Parse monetary values to exact decimal values without binary floating-point conversion. V1 accepts two fractional digits; extra precision is an issue and is never rounded.
- Record the source representation for any invalid date, amount, balance, or direction.
- Reject or report unsupported currency; no FX conversion is implied.
- Do not convert a negative amount to a direction unless the mapping explicitly defines that sign convention.
- Keep file order and parsed transaction date separate; do not sort away source ordering. Reconciliation uses the mapping's declared ordering convention; an absent convention makes reconciliation unavailable.
- Do not drop duplicate-looking rows; flag them for review.

## File and row status

Malformed individual rows are retained as raw source rows with linked issues. Valid rows from the same structurally readable file may continue and are stored with statement status `accepted_with_issues`. A file with unusable structure, unsupported format, or unusable mapping returns `422`; raw file bytes and row contents are not retained. The result includes raw, parsed, and invalid row counts.

## Decisions required before implementation

1. Exact supported amount layouts and bank-specific mappings.
2. Supported explicit date formats, number grouping, currency symbols, negative values, and CR/DR suffixes.
3. Encoding, delimiter, quoting, BOM handling, and whether preamble/footer rows are supported.
4. Reconciliation convention and tolerance for each supported mapping.
5. Currency behavior for non-INR input.
6. Whether checksum-based duplicate-file detection is needed in a later authenticated workflow.

The architecture settles preservation, decimal scale, and file-versus-row error behavior above. Remaining choices are tracked in [decisions.md](decisions.md).

## Related documents

See [data model](data-model.md), [validation and reconciliation](validation-and-reconciliation.md), and [architecture](architecture.md).

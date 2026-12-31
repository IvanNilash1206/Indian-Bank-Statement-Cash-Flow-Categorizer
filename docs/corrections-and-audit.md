# Local correction and audit contract

Phase 4 local synthetic use has one fixed principal, `local_developer`. This is not an authenticated production role. The principal can append a candidate-category correction to a transaction in a selected statement. Supported labels are the deterministic taxonomy's candidate labels, ATM/cash withdrawal, return, and unknown/review-needed.

Each correction requires a reason and the currently displayed category. The server locks the transaction, rejects stale categories with 409, inserts an audit record, and updates only derived classification fields in one transaction. Raw source text, dates, directions, amounts, balances, source identity, and validation issues cannot be corrected through this interface. An analyst can revert a label only by appending another correction with a reason. History records fixed actor, UTC time, previous/new category, reason, statement/transaction ID, and UUID event ID. Database triggers reject history update or deletion.

Category corrections affect subsequent candidate-based indicators, not gross ledger arithmetic. The transaction's classification method becomes human_review with confidence unknown. Original rule explanations remain recoverable in the audit event's previous-classification snapshot; no validated purpose or calibrated confidence is implied. Empty category is treated as unknown for legacy imports.

Routes: GET/POST `/api/v1/statements/{id}/transactions/{transaction_id}/corrections`. Every record is statement scoped. No delete/edit-history endpoint exists. Corrections do not establish real-data readiness; production authentication, authorization, retention, and audited access remain blocked by the architecture gate.

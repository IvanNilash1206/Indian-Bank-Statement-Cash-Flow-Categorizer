# Product
<!-- impeccable:product-schema 1 -->
## Platform
web
## Stack
React, TypeScript, Vite; FastAPI and PostgreSQL backend per architecture.
## Users
People practising statement review, including nontechnical users and credit analysts. The local application explains cash flow using synthetic examples.
## Product Purpose
Inspect ledger quality, recurring candidates, cash-flow metrics, and the source rows supporting each result.
## Operating Context
Local single-tenant workspace backed by the linked Neon development database. Upload synthetic CSV, select a statement, inspect summaries, transactions, issues, and evidence.
## Capabilities and Constraints
Money stays decimal text; all financial calculations come from the backend. Unknown and unavailable outcomes remain visible. Real customer data and public deployment are outside v1. Local category corrections require reasons and retain append-only history. Production identity/roles remain gated.
## Product Principles
Preserve source evidence. State uncertainty. Keep calculations reproducible.

## User-facing explanation
The workspace uses plain-language labels and guided practice-data upload. The About Us page explains the problem, the overall approach, limitations, and usage steps without implementation details.

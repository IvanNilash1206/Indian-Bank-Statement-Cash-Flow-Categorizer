# Fintech interface research and redesign

User requested web research and a substantive new design after rejecting the earlier green workspace. Sources inspected:

- Mercury Insights: https://mercury.com/insights and https://support.mercury.com/hc/en-us/articles/38790547830036-Viewing-cashflow-and-transactions-data-on-your-Transactions-page — financial overview with cash-flow graphics and transaction exploration. Adopted overview-to-evidence navigation and charts beside financial records.
- Ramp Reporting: https://ramp.com/reporting and https://ramp.com/training — financial summaries, navigable dashboards and transaction-level follow-through. Adopted persistent navigation, compact financial hierarchy and structured data tables.
- Quantify by Merkur Design: https://merkurdesign.com/works/quantify — finance dashboard case study focused on readable transactional information. Used as a hierarchy/density comparison.

The implementation adapts those general patterns into an original Ledger Review identity: ink navigation, violet chart/selection accents, neutral canvas, white data surfaces, and tabular financial values. No third-party product assets, balances, account controls, claims, or AI features are imported.

Dashboard figures are backend metrics. Chart heights are Decimal percentages of the largest monthly credit/debit total across the statement, delivered as strings. Exact amounts remain in the table and accessible chart labels. Bar clicks open source evidence. The sample CTA imports the existing fictional CSV only after the user clicks; it does not fabricate display-only balances.

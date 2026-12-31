# Six-month synthetic upload scenario

CSV: synthetic_six_months.csv. All counterparties are fictional; no account identifiers or customer data are included. Covers 2026-01-01 through 2026-06-30, with 48 transactions, six credits and 42 debits.

Upload the file using the normal synthetic_in_standard mapping. Or download it from the running UI server at /synthetic_six_months.csv. The exact monetary strings and expected output are recorded in expected_results.json.

Every month: salary INR 60000.00; EMI Alpha 10000.00; EMI Beta 5000.00; rent 15000.00; electricity 2000.00; broadband 1000.00; cash withdrawals 3000.00 and 2000.00. Gross monthly debits 38000.00 and net cash flow 22000.00.

Expected: accepted, 48 parsed rows, zero invalid rows/issues, reconciled. Six recurring flows: salary, two EMIs, rent, and two utilities. Income 60000.00/month; debt 15000.00/month; recurring obligations 33000.00/month; FOIR 25.00%; estimated surplus 27000.00/month. Surplus excludes the cash withdrawals; gross net flow includes them. Cash ratio 13.16%, six-month cash 30000.00, gross credits 360000.00, gross debits 228000.00 and net flow 132000.00. Income variability 0.00%. Return and gambling matches zero. No irregular earned-income candidates, so that metric is unavailable. Loan-app subtype metric remains unavailable.

The fictional opening balance is assumed to be 10000.00; the CSV first reports 70000.00 after the January salary. The backend checks subsequent adjacent balances, not the assumed opening balance. Month-end balances: January 32000.00; February 54000.00; March 76000.00; April 98000.00; May 120000.00; June 142000.00. Calendar-day EOD minimum 32000.00, maximum 180000.00, average 96607.73. Burn 1288.14/day uses January 5 through June 30 (177 days). Low-balance metrics are unavailable unless configured; a threshold of 1000.00 yields zero days/runs.

Rules identify candidates, not verified purpose. Categories are designed to exercise this application's supported patterns; this is a regression/demo fixture, not evidence of real-world performance. Each import creates a new statement. Category corrections can change derived estimates.

Reproduce and check, from repository root:

```powershell
.\backend\.venv\Scripts\python.exe examples/six_months/generate_and_check.py
```

The generator computes ground-truth totals/calendar balances with Decimal, compares them to the real parser, normalizer, narration rules, validation, monthly summaries and indicators, and synchronizes the public download only after checks pass. It does not connect to Neon or create an import automatically.

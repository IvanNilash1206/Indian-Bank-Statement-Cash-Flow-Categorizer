"""Generate fictional six-month ledger and verify it against the application pipeline."""
from pathlib import Path
from calendar import monthrange
import csv
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from dataclasses import replace
import json
import time
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
D = Decimal
fmt = lambda value: format(value.quantize(D('0.01'), rounding=ROUND_HALF_UP), '.2f')
rows = []
balance = D('10000.00')
for month in range(1, 7):
    events = [
        (1, '60000.00', 'CR', 'NEFT CR-SYNTH ORBIT SOFTWARE-SALARY'),
        (5, '10000.00', 'DR', 'NACH/SYNTH LENDER ALPHA/EMI'),
        (6, '5000.00', 'DR', 'NACH/SYNTH LENDER BETA/EMI'),
        (7, '15000.00', 'DR', 'NEFT/DR/SYNTH HOME OWNER/RENT'),
        (10, '2000.00', 'DR', 'UPI/DR/SYNTH POWER/UTILITY ELECTRICITY'),
        (12, '1000.00', 'DR', 'UPI/DR/SYNTH INTERNET/UTILITY BROADBAND'),
        (15, '3000.00', 'DR', 'ATM/CASH WITHDRAWAL/SYNTH TERMINAL'),
        (monthrange(2026, month)[1], '2000.00', 'DR', 'ATM/CASH WITHDRAWAL/SYNTH TERMINAL'),
    ]
    for day, amount, direction, narration in events:
        balance += D(amount) if direction == 'CR' else -D(amount)
        rows.append({'transaction_date':date(2026, month, day).isoformat(), 'amount':amount,
                     'direction':direction, 'narration':narration, 'balance':fmt(balance), 'currency':'INR'})
with (OUT/'synthetic_six_months.csv').open('w', encoding='utf-8', newline='') as stream:
    writer = csv.DictWriter(stream,fieldnames=['transaction_date','amount','direction','narration','balance','currency'])
    writer.writeheader();writer.writerows(rows)

# Independent ground truth: fixed scenario components and calendar-day balances.
expected = {
    'recurring_monthly_income':'60000.00',
    'recurring_mandatory_obligations':'33000.00',
    'recurring_debt_monthly':'15000.00',
    'foir_percent':'25.00',
    'estimated_monthly_surplus':'27000.00',
    'cash_withdrawals_total':'30000.00',
    'usable_debits_total':'228000.00',
    'cash_withdrawal_ratio_percent':fmt(D('30000')/D('228000')*D('100')),
    'average_daily_debit_burn':fmt(D('228000')/D((date(2026,6,30)-date(2026,1,5)).days+1)),
    'recurring_income_variability_percent':'0.00',
    'return_count_last_90_days':'0',
    'return_count_full_observed_period':'0',
    'betting_gambling_candidate_debits':'0.00',
}
daily = []
last_balance = D('10000.00')
by_day = {date.fromisoformat(row['transaction_date']):D(row['balance']) for row in rows}
current = date(2026,1,1)
while current <= date(2026,6,30):
    last_balance = by_day.get(current,last_balance)
    daily.append(last_balance)
    current += timedelta(days=1)
expected.update(end_of_day_balance_min=fmt(min(daily)),end_of_day_balance_max=fmt(max(daily)),end_of_day_balance_average=fmt(sum(daily)/D(len(daily))))

from app.config.mappings import SYNTHETIC_IN_STANDARD_V1 as mapping
from app.ingestion.csv_reader import parse_csv_bytes
from app.normalization.normalizer import normalize_row
from app.interpretation.narration import apply_narration_rules
from app.validation.validator import validate_statement_rows
from app.metrics.cash_flow_analysis import CashFlowTransaction, compute_cash_flow_analysis
from app.metrics.monthly_summary import SummaryTransactionInput, compute_monthly_summaries
sid=uuid4()
parsed = parse_csv_bytes((OUT/'synthetic_six_months.csv').read_bytes(),mapping,max_data_rows=50000,deadline_monotonic=time.monotonic()+30)
normalized=[]
for source in parsed.rows:
    item=normalize_row(statement_id=sid,source_row=source,header_count=len(parsed.headers),mapping=mapping)
    assert item.transaction is not None
    normalized.append(replace(item,transaction=apply_narration_rules(item.transaction)))
validation=validate_statement_rows(statement_id=sid,rows=tuple(normalized),mapping=mapping)
assert not validation.issues and not any(item.issues for item in normalized)
assert validation.reconciliation_status.value == 'reconciled'
txns=[item.transaction for item in normalized]
analysis=compute_cash_flow_analysis(transactions=[CashFlowTransaction(**{field:getattr(t,field) for field in CashFlowTransaction.__dataclass_fields__}) for t in txns],issues=[],currency='INR',reconciliation_status=validation.reconciliation_status,invalid_row_count=0)
actual={metric.metric_id:metric.value for metric in analysis.metrics}
for key,value in expected.items():
    assert actual[key] == value, (key,value,actual[key])
assert len(analysis.recurring_flows)==6
monthly,_=compute_monthly_summaries(transactions=[SummaryTransactionInput(**{field:getattr(t,field) for field in SummaryTransactionInput.__dataclass_fields__}) for t in txns],issues=[],currency='INR',reconciliation_status=validation.reconciliation_status,invalid_row_count=0)
assert len(monthly)==6
for result in monthly:
    assert result.total_credits==D('60000') and result.total_debits==D('38000') and result.net_cash_flow==D('22000')
report={'synthetic_only':True,'period_start':'2026-01-01','period_end':'2026-06-30','rows':48,'issues':0,'reconciliation':'reconciled','opening_balance_assumed':'10000.00','closing_balance':'142000.00','monthly_credits':'60000.00','monthly_debits':'38000.00','monthly_net':'22000.00','recurring_flows':6,'expected_metrics':expected,'unavailable':['irregular_earned_income_total (no irregular candidates)','low_balance_days (unless threshold configured)','longest_low_balance_run (unless threshold configured)','short_term_loan_app_outflows (no validated catalogue)']}
(OUT/'expected_results.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
print(json.dumps(report,indent=2))

# Keep the UI-download copy identical after verification succeeds.
import shutil
shutil.copyfile(OUT / "synthetic_six_months.csv", ROOT / "frontend/public/synthetic_six_months.csv")

import unittest
from decimal import Decimal
from types import SimpleNamespace
from app.metrics.monthly_summary import chart_percentages

class ChartProjectionTests(unittest.TestCase):
    def test_common_scale_uses_exact_decimal_strings(self):
        rows=[SimpleNamespace(month="2026-01",total_credits=Decimal("60000.00"),total_debits=Decimal("38000.00")),SimpleNamespace(month="2026-02",total_credits=Decimal("30000.00"),total_debits=Decimal("0.01"))]
        self.assertEqual(chart_percentages(rows),{"2026-01":("100.00","63.33"),"2026-02":("50.00","0.00")})
    def test_empty_or_zero_totals_have_zero_heights(self):
        self.assertEqual(chart_percentages([]),{})
        self.assertEqual(chart_percentages([SimpleNamespace(month="2026-01",total_credits=None,total_debits=None)]),{"2026-01":("0.00","0.00")})

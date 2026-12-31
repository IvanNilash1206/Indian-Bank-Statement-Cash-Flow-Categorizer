"""Synthetic labeled coverage for Phase 2 narration rules."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from app.domain.enums import Direction
from app.interpretation.evaluation import evaluate_labeled_examples
from app.interpretation.narration import NARRATION_RULE_VERSION, interpret_narration

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "narration_labeled.json"


class NarrationRuleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.examples = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))

    def test_labeled_synthetic_cases_match_expected_rails_counterparties_and_categories(self) -> None:
        for example in self.examples:
            with self.subTest(example=example["id"]):
                result = interpret_narration(
                    example["raw_narration"],
                    Direction(example["direction"]),
                )
                self.assertEqual(result.payment_rail, example["expected_rail"])
                self.assertEqual(result.counterparty, example["expected_counterparty"])
                self.assertEqual(result.category, example["expected_category"])
                self.assertEqual(result.rule_version, NARRATION_RULE_VERSION)
                self.assertTrue(result.reason)
                self.assertTrue(result.caveat)

    def test_evaluation_report_includes_confusion_precision_recall_and_unknown_rate(self) -> None:
        report = evaluate_labeled_examples(self.examples)
        self.assertEqual(report["total"], 11)
        self.assertEqual(report["correct"], 11)
        self.assertEqual(report["unknown_count"], 2)
        self.assertIn("unknown_review_needed", report["confusion_matrix"])
        for metrics in report["categories"].values():
            self.assertEqual(metrics["precision"], 1.0)
            self.assertEqual(metrics["recall"], 1.0)

    def test_sensitive_keyword_result_has_review_only_caveat(self) -> None:
        example = next(row for row in self.examples if row["id"] == "synthetic_betting_review_011")
        result = interpret_narration(example["raw_narration"], Direction(example["direction"]))
        self.assertEqual(result.category, "betting_gambling_candidate")
        self.assertIn("not proof", result.caveat)

    def test_identifier_cleanup_does_not_replace_raw_narration(self) -> None:
        raw = "UPI/DR/412398712345/SWIGGY-BLR/YESB/swiggy@ybl/Food"
        result = interpret_narration(raw, Direction.DEBIT)
        self.assertNotIn("412398712345", result.normalized_narration)
        self.assertNotIn("@", result.normalized_narration)
        self.assertEqual(result.counterparty, "Swiggy")


if __name__ == "__main__":
    unittest.main()

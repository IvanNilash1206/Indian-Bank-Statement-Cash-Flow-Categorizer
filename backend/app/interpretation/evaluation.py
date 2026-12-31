"""Small deterministic evaluation report for labeled synthetic narration cases."""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from typing import Any

from app.domain.enums import Direction
from app.interpretation.narration import interpret_narration


def evaluate_labeled_examples(examples: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Return confusion counts and per-category precision/recall for test fixtures."""
    if not examples:
        raise ValueError("At least one labeled example is required.")

    matrix: dict[str, Counter[str]] = {}
    predicted_counts: Counter[str] = Counter()
    actual_counts: Counter[str] = Counter()
    true_positives: Counter[str] = Counter()
    unknown_predictions = 0

    for example in examples:
        actual = str(example["expected_category"])
        result = interpret_narration(
            str(example.get("raw_narration") or ""),
            Direction(str(example["direction"])),
        )
        predicted = result.category
        matrix.setdefault(actual, Counter())[predicted] += 1
        actual_counts[actual] += 1
        predicted_counts[predicted] += 1
        if actual == predicted:
            true_positives[actual] += 1
        if predicted == "unknown_review_needed":
            unknown_predictions += 1

    categories = sorted(set(actual_counts) | set(predicted_counts))
    metrics = {
        category: {
            "support": actual_counts[category],
            "predicted": predicted_counts[category],
            "precision": (
                true_positives[category] / predicted_counts[category]
                if predicted_counts[category]
                else 0.0
            ),
            "recall": (
                true_positives[category] / actual_counts[category]
                if actual_counts[category]
                else 0.0
            ),
        }
        for category in categories
    }
    return {
        "total": len(examples),
        "correct": sum(true_positives.values()),
        "unknown_count": unknown_predictions,
        "unknown_rate": unknown_predictions / len(examples),
        "categories": metrics,
        "confusion_matrix": {
            actual: {predicted: row[predicted] for predicted in categories if row[predicted]}
            for actual, row in sorted(matrix.items())
        },
    }

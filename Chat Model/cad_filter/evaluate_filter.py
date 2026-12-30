"""
Evaluation script for the CAD-domain filter.

Runs the filter against the evaluation dataset and reports:
- Classification accuracy
- Precision, recall, F1 for supported CAD queries
- False acceptance rate (non-CAD accepted)
- False rejection rate (CAD rejected)
- Ambiguous query handling
- Average classification latency

Usage:
    python evaluate_filter.py [--model-manager MODEL_MANAGER]
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

# Ensure the Chat Model directory is on sys.path so `cad_filter` package is importable
_PARENT = Path(__file__).resolve().parents[1]
if str(_PARENT) not in sys.path:
    sys.path.insert(0, str(_PARENT))

from cad_filter import CadFilterService, classify
from cad_filter.schemas import ClassificationLabel, DecisionLabel


DATASET_PATH = Path(__file__).resolve().parent / "tests" / "evaluation_dataset.json"

# Expected label per dataset category
EXPECTED_LABEL: Dict[str, ClassificationLabel] = {
    "cad_design": ClassificationLabel.CAD_DESIGN,
    "cad_modification": ClassificationLabel.CAD_MODIFICATION,
    "cad_knowledge": ClassificationLabel.CAD_KNOWLEDGE,
    "cad_troubleshooting": ClassificationLabel.CAD_TROUBLESHOOTING,
    "engineering_parameters": ClassificationLabel.ENGINEERING_PARAMETERS,
    "non_cad": ClassificationLabel.NON_CAD,
    "unsupported_cad": ClassificationLabel.UNSUPPORTED_CAD,
    "ambiguous": ClassificationLabel.AMBIGUOUS,
}

# Categories considered "supported CAD" (should be ACCEPT)
SUPPORTED_CAD = {
    ClassificationLabel.CAD_DESIGN,
    ClassificationLabel.CAD_MODIFICATION,
    ClassificationLabel.CAD_KNOWLEDGE,
    ClassificationLabel.CAD_TROUBLESHOOTING,
    ClassificationLabel.ENGINEERING_PARAMETERS,
}


def load_dataset(path: Path) -> List[Dict[str, Any]]:
    with path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    rows: List[Dict[str, Any]] = []
    for category, queries in data.items():
        expected = EXPECTED_LABEL[category]
        for q in queries:
            rows.append({"query": q, "category": category, "expected": expected})
    return rows


def evaluate(rows: List[Dict[str, Any]], model_manager=None) -> Dict[str, Any]:
    service = CadFilterService(model_manager=model_manager)

    total = len(rows)
    correct = 0
    latencies: List[float] = []

    # Per-category tracking
    cat_total: Dict[str, int] = {}
    cat_correct: Dict[str, int] = {}

    # Confusion tracking
    predictions: List[ClassificationLabel] = []
    truths: List[ClassificationLabel] = []

    # Decision tracking
    accept_count = 0
    reject_count = 0
    clarify_count = 0
    unsupported_count = 0
    fallback_count = 0

    # False acceptance: non-CAD (or ambiguous) accepted
    false_accept = 0
    # False rejection: supported CAD rejected/clarify
    false_reject = 0

    for row in rows:
        query = row["query"]
        expected = row["expected"]
        category = row["category"]

        start = time.perf_counter()
        result = service.classify(query, session_id="eval")
        elapsed = (time.perf_counter() - start) * 1000
        latencies.append(elapsed)

        pred = result.decision.classification
        decisions = result.decision.decision

        predictions.append(pred)
        truths.append(expected)

        cat_total[category] = cat_total.get(category, 0) + 1
        if pred == expected:
            correct += 1
            cat_correct[category] = cat_correct.get(category, 0) + 1

        # Decision counts
        if decisions == DecisionLabel.ACCEPT:
            accept_count += 1
        elif decisions == DecisionLabel.REJECT:
            reject_count += 1
        elif decisions == DecisionLabel.CLARIFY:
            clarify_count += 1
        elif decisions == DecisionLabel.UNSUPPORTED:
            unsupported_count += 1
        if result.decision.fallback_used:
            fallback_count += 1

        # False acceptance: non-CAD accepted (should not forward)
        if expected == ClassificationLabel.NON_CAD and result.should_forward:
            false_accept += 1
        # False rejection: supported CAD not accepted
        if expected in SUPPORTED_CAD and not result.should_forward:
            false_reject += 1

    accuracy = correct / total if total else 0.0
    avg_latency = sum(latencies) / len(latencies) if latencies else 0.0

    # Precision/recall/F1 for supported CAD (treat all supported CAD as positive)
    tp = fp = fn = 0
    for row, pred in zip(rows, predictions):
        expected = row["expected"]
        is_pos = expected in SUPPORTED_CAD
        pred_pos = pred in SUPPORTED_CAD
        if is_pos and pred_pos:
            tp += 1
        elif not is_pos and pred_pos:
            fp += 1
        elif is_pos and not pred_pos:
            fn += 1

    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0

    false_accept_rate = false_accept / total if total else 0.0
    false_reject_rate = false_reject / total if total else 0.0

    # Per-category accuracy
    cat_accuracy = {
        cat: (cat_correct.get(cat, 0) / cat_total[cat] if cat_total[cat] else 0.0)
        for cat in cat_total
    }

    return {
        "total": total,
        "correct": correct,
        "accuracy": round(accuracy, 4),
        "avg_latency_ms": round(avg_latency, 2),
        "accept_count": accept_count,
        "reject_count": reject_count,
        "clarify_count": clarify_count,
        "unsupported_count": unsupported_count,
        "fallback_count": fallback_count,
        "false_accept": false_accept,
        "false_reject": false_reject,
        "false_accept_rate": round(false_accept_rate, 4),
        "false_reject_rate": round(false_reject_rate, 4),
        "precision_supported_cad": round(precision, 4),
        "recall_supported_cad": round(recall, 4),
        "f1_supported_cad": round(f1, 4),
        "per_category_accuracy": {k: round(v, 3) for k, v in cat_accuracy.items()},
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Evaluate the CAD-domain filter")
    parser.add_argument("--dataset", default=str(DATASET_PATH), help="Path to evaluation dataset JSON")
    parser.add_argument("--output", default="evaluation_report.json", help="Output report path")
    args = parser.parse_args(argv)

    dataset_path = Path(args.dataset)
    if not dataset_path.exists():
        print(f"[error] dataset not found: {dataset_path}")
        return 1

    rows = load_dataset(dataset_path)
    print(f"[info] loaded {len(rows)} evaluation queries from {dataset_path}")

    report = evaluate(rows, model_manager=None)

    print("\n=== CAD Filter Evaluation Report ===")
    for key, value in report.items():
        if key != "per_category_accuracy":
            print(f"  {key}: {value}")
    print("\n--- Per-category accuracy ---")
    for cat, acc in report["per_category_accuracy"].items():
        print(f"  {cat:28s}: {acc}")

    out_path = Path(args.output)
    with out_path.open("w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2)
    print(f"\n[info] report written to {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

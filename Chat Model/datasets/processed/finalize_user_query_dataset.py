from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parent
RESULTS_PATH = ROOT / "user_query_models" / "processing_results.jsonl"
FINAL_DIR = ROOT / "user_query_models" / "finalized"
SUMMARY_PATH = ROOT / "user_query_models" / "dataset_finalization_summary.json"
FINAL_RECORDS_PATH = ROOT / "user_query_models" / "finalized_records.jsonl"


def ensure_record_valid(record: Dict[str, Any]) -> Dict[str, Any]:
    macro_path = Path(record.get("macro_file", ""))
    output_files = record.get("output_files", {})
    fcstd_path = Path(output_files.get("fcstd", ""))
    step_path = Path(output_files.get("step", ""))

    checks = {
        "macro_exists": macro_path.exists() and macro_path.stat().st_size > 0,
        "fcstd_exists": fcstd_path.exists() and fcstd_path.stat().st_size > 0,
        "step_exists": step_path.exists() and step_path.stat().st_size > 0,
        "execution_passed": record.get("execution_result", {}).get("status") == "success",
        "validation_passed": record.get("validation_result", {}).get("status") == "passed",
    }
    checks["all_checks_passed"] = all(checks.values())
    return checks


def finalize_dataset() -> Dict[str, Any]:
    FINAL_DIR.mkdir(parents=True, exist_ok=True)
    finalized_rows: List[Dict[str, Any]] = []
    all_rows: List[Dict[str, Any]] = []
    passed = 0
    failed = 0

    with RESULTS_PATH.open("r", encoding="utf-8") as source:
        for line in source:
            if not line.strip():
                continue
            row = json.loads(line)
            checks = ensure_record_valid(row)
            row["quality_checks"] = checks
            all_rows.append(row)

            if checks["all_checks_passed"]:
                passed += 1
                finalized_rows.append({
                    "id": row.get("id"),
                    "input": row.get("input"),
                    "output": row.get("input"),
                    "macro_file": row.get("macro_file"),
                    "fcstd_file": row.get("output_files", {}).get("fcstd"),
                    "step_file": row.get("output_files", {}).get("step"),
                    "quality_checks": checks,
                })
            else:
                failed += 1

    summary = {
        "total_records": len(all_rows),
        "passed": passed,
        "failed": failed,
        "status": "complete" if failed == 0 else "partial",
        "generated_at": __import__("datetime").datetime.utcnow().isoformat() + "Z",
    }

    with FINAL_RECORDS_PATH.open("w", encoding="utf-8") as dest:
        for row in finalized_rows:
            dest.write(json.dumps(row, ensure_ascii=False) + "\n")

    SUMMARY_PATH.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


if __name__ == "__main__":
    summary = finalize_dataset()
    print(json.dumps(summary, indent=2))

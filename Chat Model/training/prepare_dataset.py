"""
Prepare GenCAD.AI datasets for Qwen 2.5 Coder 7B CAD fine-tuning.

Converts existing GenCAD JSONL datasets (requirement extraction, synthetic
CAD commands, user queries) into Alpaca-style instruction/response JSONL
suitable for LoRA/QLoRA training.

Usage:
    python prepare_dataset.py --input datasets/processed/structured_250_queries.jsonl \
                              --output datasets/train.jsonl \
                              --split train

    python prepare_dataset.py --input datasets/processed/structured_250_queries.jsonl \
                              --output datasets/validation.jsonl \
                              --split validation

    python prepare_dataset.py --generate-synthetic --count 500 --part-type plate \
                              --output datasets/train.jsonl
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
from pathlib import Path
from typing import Any, Dict, List, Optional

# Reuse the synthetic factory already in the repo so generated examples match
# the exact FreeCAD command schema your controller expects.
try:
    from dataset_factory import SyntheticDatasetFactory  # type: ignore
except Exception:  # pragma: no cover - allows standalone use
    SyntheticDatasetFactory = None  # type: ignore


SYSTEM_INSTRUCTION = (
    "You are an expert FreeCAD automation engineer. Convert natural language "
    "CAD requests into precise JSON command sequences. Output ONLY valid JSON, "
    "no markdown code blocks. Use metric units (mm). Follow FreeCAD order: "
    "create_document -> create_body -> create_sketch -> add geometry -> "
    "pad/pocket/hole -> export_stl. All dimensions in millimeters, use floats "
    "(e.g. 50.0). Valid operations: create_document, create_body, "
    "create_sketch, add_rectangle, add_circle, add_line, pad, pocket, hole, "
    "revolve, fillet, chamfer, export_stl."
)


def _make_id(prefix: str, payload: str) -> str:
    return f"{prefix}_{hashlib.sha256(payload.encode('utf-8')).hexdigest()[:12]}"


def _convert_extraction_record(record: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Convert a requirement-extraction style record to instruction format.

    Expected source keys: input (natural language), output (structured dict),
    metadata (optional).
    """
    user_input = record.get("input") or record.get("prompt") or ""
    output = record.get("output", {})
    if not user_input:
        return None
    output_str = json.dumps(output, ensure_ascii=False, sort_keys=True)
    return {
        "id": _make_id("req", user_input),
        "instruction": SYSTEM_INSTRUCTION,
        "input": user_input,
        "output": output_str,
        "metadata": record.get("metadata", {}),
        "source": "extraction",
    }


def _convert_command_record(record: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Convert a synthetic CAD command record (dataset_factory output)."""
    user_input = record.get("input") or record.get("prompt") or ""
    commands = record.get("commands") or record.get("output")
    if not user_input or commands is None:
        return None
    output_str = json.dumps({"commands": commands}, ensure_ascii=False, sort_keys=True)
    return {
        "id": _make_id("cmd", user_input),
        "instruction": SYSTEM_INSTRUCTION,
        "input": user_input,
        "output": output_str,
        "metadata": record.get("metadata", {}),
        "source": "synthetic_commands",
    }


def convert_jsonl(input_path: Path) -> List[Dict[str, Any]]:
    """Read a JSONL file and convert each record to training format."""
    converted: List[Dict[str, Any]] = []
    with input_path.open("r", encoding="utf-8") as fh:
        for line_no, line in enumerate(fh, 1):
            line = line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                print(f"[warn] skipping unparseable line {line_no}: {exc}")
                continue

            item = _convert_command_record(record) or _convert_extraction_record(record)
            if item is not None:
                converted.append(item)

    print(f"[info] converted {len(converted)} records from {input_path}")
    return converted


def generate_synthetic(count: int, part_type: str, seed: int = 0) -> List[Dict[str, Any]]:
    """Generate synthetic CAD command training records."""
    if SyntheticDatasetFactory is None:
        raise RuntimeError("dataset_factory.py not importable; cannot generate synthetic data")
    factory = SyntheticDatasetFactory(seed=seed)
    records = factory.generate_records(count, part_type=part_type)
    converted: List[Dict[str, Any]] = []
    for record in records:
        item = _convert_command_record(record)
        if item is not None:
            converted.append(item)
    print(f"[info] generated {len(converted)} synthetic {part_type} records")
    return converted


def write_jsonl(records: List[Dict[str, Any]], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8", newline="\n") as fh:
        for record in records:
            fh.write(json.dumps(record, ensure_ascii=False, sort_keys=True))
            fh.write("\n")
    print(f"[info] wrote {len(records)} records to {output_path}")


def split_by_tag(records: List[Dict[str, Any]], split: str) -> List[Dict[str, Any]]:
    """Filter records by the metadata split tag set by dataset_factory."""
    result = []
    for record in records:
        tag = (record.get("metadata") or {}).get("split", "train")
        if tag == split:
            result.append(record)
    return result


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Prepare GenCAD datasets for Qwen CAD fine-tuning"
    )
    parser.add_argument("--input", type=Path, help="Source JSONL file to convert")
    parser.add_argument("--output", type=Path, required=True, help="Output JSONL path")
    parser.add_argument(
        "--split",
        choices=["train", "validation", "test"],
        default="train",
        help="Split tag to keep (only meaningful if source has split metadata)",
    )
    parser.add_argument(
        "--generate-synthetic",
        action="store_true",
        help="Generate synthetic plate/shaft/bracket records instead of converting a file",
    )
    parser.add_argument("--count", type=int, default=500, help="Synthetic records to generate")
    parser.add_argument(
        "--part-type",
        choices=["plate", "shaft", "bracket"],
        default="plate",
        help="Synthetic part type",
    )
    parser.add_argument("--seed", type=int, default=0, help="Synthetic random seed")
    args = parser.parse_args(argv)

    if args.generate_synthetic:
        records = generate_synthetic(args.count, args.part_type, seed=args.seed)
    elif args.input:
        records = convert_jsonl(args.input)
        if args.split:
            records = split_by_tag(records, args.split)
            print(f"[info] kept {len(records)} records with split='{args.split}'")
    else:
        parser.error("either --input or --generate-synthetic is required")

    # De-duplicate by input text while preserving first occurrence
    seen = set()
    unique: List[Dict[str, Any]] = []
    for record in records:
        key = record["input"]
        if key in seen:
            continue
        seen.add(key)
        unique.append(record)

    # Deterministic shuffle so splits are stable across runs
    rng = random.Random(42)
    rng.shuffle(unique)

    write_jsonl(unique, args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

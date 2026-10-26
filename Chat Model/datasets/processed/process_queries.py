#!/usr/bin/env python
from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
DEFAULT_INPUT = ROOT / "requirement_understanding_from_user.jsonl"
DEFAULT_OUTPUT = ROOT / "structured_user_queries_v2.jsonl"
NUMBER = r"\d+(?:\.\d+)?"
UNIT_PATTERN = r"mm|cm|inches?|\""


def to_mm(value: str, unit: str | None) -> float:
    amount = float(value)
    normalized_unit = (unit or "mm").lower()
    if normalized_unit == "cm":
        return amount * 10
    if normalized_unit in {"in", "inch", "inches", '"'}:
        return amount * 25.4
    return amount


def count_value(text: str | None) -> int | None:
    if not text:
        return None
    word_counts = {
        "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
        "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    }
    match = re.search(r"\b(\d+|one|two|three|four|five|six|seven|eight|nine|ten)\b", text.lower())
    if not match:
        return None
    token = match.group(1)
    return int(token) if token.isdigit() else word_counts[token]


def detect_part_type(query: str) -> str:
    text = query.lower()
    categories = (
        ("shaft", r"\b(stepped\s+)?shaft\b|\bspindle\b|\baxle\b"),
        ("bracket", r"\bbracket\b|\b\w+-shaped\s+support\b"),
        ("housing", r"\bhousing\b|\benclosure\b|\bgearbox\b"),
        ("flange", r"\bflange\b"),
        ("plate", r"\bplate\b|\bpanel\b"),
        ("spacer", r"\bspacer\b"),
        ("hinge", r"\bhinge\b"),
        ("mount", r"\bmount(?:ing)?\b"),
        ("cylinder", r"\bcylinder\b|\bknob\b"),
        ("cone", r"\bcone\b"),
        ("prism", r"\bprism\b"),
        ("block", r"\bblock\b"),
        ("gear", r"\bgears?\b"),
        ("pulley", r"\bpulley\b"),
        ("bearing", r"\bbearing\b"),
        ("clamp", r"\bclamp\b"),
        ("fastener", r"\b(bolt|screw|nut|fastener)\b"),
        ("assembly", r"\bassembly\b|\bmechanism\b"),
    )
    for part_type, pattern in categories:
        if re.search(pattern, text):
            return part_type
    return "unknown"


def extract_requirements(query: str) -> dict[str, Any]:
    text = query.lower()
    part_type = detect_part_type(query)
    dimensions: dict[str, Any] = {}
    features: dict[str, Any] = {}
    warnings: list[str] = []

    dimension_triplet = re.search(
        rf"({NUMBER})\s*({UNIT_PATTERN})?\s*[x×]\s*"
        rf"({NUMBER})\s*({UNIT_PATTERN})?\s*[x×]\s*"
        rf"({NUMBER})\s*({UNIT_PATTERN})?",
        text,
    )
    if dimension_triplet:
        values = [
            to_mm(dimension_triplet.group(1), dimension_triplet.group(2)),
            to_mm(dimension_triplet.group(3), dimension_triplet.group(4)),
            to_mm(dimension_triplet.group(5), dimension_triplet.group(6)),
        ]
        dimensions.update(zip(("width", "height", "thickness"), values))

    labeled_dimensions = (
        ("width", rf"(?:width|wide)\s*(?:of\s*)?({NUMBER})\s*({UNIT_PATTERN})?|({NUMBER})\s*({UNIT_PATTERN})?\s*wide"),
        ("height", rf"(?:height|tall)\s*(?:of\s*)?({NUMBER})\s*({UNIT_PATTERN})?|({NUMBER})\s*({UNIT_PATTERN})?\s*tall"),
        ("length", rf"(?:length|long)\s*(?:of\s*)?({NUMBER})\s*({UNIT_PATTERN})?|({NUMBER})\s*({UNIT_PATTERN})?\s*long"),
        ("thickness", rf"(?:thickness|thick)\s*(?:of\s*)?({NUMBER})\s*({UNIT_PATTERN})?|({NUMBER})\s*({UNIT_PATTERN})?\s*thick"),
        ("diameter", rf"(?:diameter|dia\.?|\u2300)\s*(?:of\s*)?({NUMBER})\s*({UNIT_PATTERN})?|({NUMBER})\s*({UNIT_PATTERN})?\s*diameter"),
    )
    for name, pattern in labeled_dimensions:
        match = re.search(pattern, text)
        if match:
            value, unit = (match.group(1), match.group(2)) if match.group(1) else (match.group(3), match.group(4))
            if name != "diameter" or part_type in {"shaft", "cylinder", "cone"} or re.search(r"\b(?:outer|overall|body)\s+diameter\b", text):
                dimensions[name] = to_mm(value, unit)

    square_prism = re.search(rf"square\s+prism.*?base\s+side\s+({NUMBER})\s*({UNIT_PATTERN})?.*?height\s*(?:of\s*)?({NUMBER})\s*({UNIT_PATTERN})?", text)
    if square_prism:
        side = to_mm(square_prism.group(1), square_prism.group(2))
        dimensions.update({
            "width": side,
            "height": side,
            "thickness": to_mm(square_prism.group(3), square_prism.group(4)),
        })

    if part_type == "shaft":
        diameter_section = re.search(r"\bdiameters?\s+(.+?)(?=,\s*lengths?\b|;|$)", text)
        length_section = re.search(r"\blengths?\s+(.+?)(?=,|;|$)", text)
        if diameter_section:
            diameter_matches = re.findall(rf"({NUMBER})\s*({UNIT_PATTERN})?", diameter_section.group(1))
            diameters = [to_mm(value, unit) for value, unit in diameter_matches]
            dimensions["section_diameters"] = diameters
            dimensions["diameter"] = max(diameters)
        if length_section:
            length_matches = re.findall(rf"({NUMBER})\s*({UNIT_PATTERN})?", length_section.group(1))
            lengths = [to_mm(value, unit) for value, unit in length_matches]
            dimensions["section_lengths"] = lengths
            dimensions["length"] = sum(lengths)

    hole_terms = r"holes?|through[- ]holes?|bores?|openings?"
    hole_match = re.search(
        rf"\b({NUMBER}|one|two|three|four|five|six|seven|eight|nine|ten)\s+"
        rf"(?:(?:evenly\s+spaced|mounting|through|axial|aligned)\s+){{0,3}}{hole_terms}",
        text,
    )
    diameter_matches = re.findall(rf"\bdiameter\s*(?:of\s*)?({NUMBER})\s*({UNIT_PATTERN})?", text)
    diameter_matches += re.findall(rf"({NUMBER})\s*({UNIT_PATTERN})\s*diameter\b", text)
    hole_diameters = sorted({to_mm(value, unit) for value, unit in diameter_matches})
    has_hole_term = re.search(hole_terms, text) is not None
    if hole_match or has_hole_term:
        count = count_value(hole_match.group(1)) if hole_match else None
        if count is None and re.search(r"\b(?:an?|one)\s+(?:axial\s+)?(?:bore|opening|hole)\b", text):
            count = 1
        features["holes"] = {"count": count, "diameters": hole_diameters}

    for feature, pattern in (
        ("fillet", r"\bfillet(?:s|ted)?\b|\bround(?:ed)?\b.*\bcorners?\b"),
        ("chamfer", r"\bchamfer(?:s|ed)?\b|\bbevel(?:s|ed)?\b"),
        ("threads", r"\bthread(?:s|ed)?\b|\bM\d+(?:\.\d+)?\b"),
        ("slots", r"\bslots?\b"),
        ("keyway", r"\bkeyways?\b"),
        ("ribs", r"\bribs?\b"),
        ("pockets", r"\bpockets?\b"),
        ("patterns", r"\bpattern\b|\bevenly\s+spaced\b|\bbolt\s+circle\b"),
        ("mirror", r"\bmirror(?:ed|ing)?\b|\bsymmetr(?:ic|ical)\b"),
        ("revolve", r"\brevolv(?:e|ed|ing)\b"),
        ("loft", r"\bloft(?:ed|ing)?\b"),
        ("sweep", r"\bsweep(?:s|ing)?\b"),
    ):
        if re.search(pattern, text):
            features[feature] = True

    radius_match = re.search(
        rf"\b(?:radius|r)\b\s*(?:of\s*)?({NUMBER})\s*({UNIT_PATTERN})?|"
        rf"({NUMBER})\s*({UNIT_PATTERN})?\s*(?:fillet|chamfer)\b",
        text,
    )
    if radius_match:
        value = radius_match.group(1) or radius_match.group(3)
        unit = radius_match.group(2) or radius_match.group(4)
        feature = "chamfer" if "chamfer" in text and "fillet" not in text else "fillet"
        features[f"{feature}_radius" if feature == "fillet" else "chamfer_distance"] = to_mm(value, unit)

    material_match = re.search(r"\b(aluminum|aluminium|steel|stainless steel|plastic|brass|copper|titanium)\b", text)
    material = material_match.group(1).replace("aluminium", "aluminum") if material_match else None
    unit_match = re.search(r"\b(mm|cm|inches?|inch)\b|\"", text)
    units = "mm" if not unit_match else unit_match.group(1) or "in"
    units_assumed = unit_match is None

    if part_type == "unknown":
        warnings.append("part_type_not_recognized")
    if not dimensions:
        warnings.append("dimensions_not_recognized")

    return {
        "part_type": part_type,
        "dimensions": dimensions,
        "features": features,
        "material": material,
        "units": units,
        "units_assumed": units_assumed,
        "parse_warnings": warnings,
    }


def process_dataset(input_path: Path, output_path: Path) -> dict[str, int]:
    processed = 0
    skipped = 0
    with input_path.open("r", encoding="utf-8") as source, output_path.open("w", encoding="utf-8") as dest:
        for line in source:
            if not line.strip():
                continue
            record = json.loads(line)
            query = str(record.get("input") or record.get("query") or "").strip()
            if not query:
                skipped += 1
                continue
            metadata = dict(record.get("metadata") or {})
            metadata.update({
                "processed_date": datetime.now(timezone.utc).isoformat(),
                "extraction_method": "rule_based_v2",
            })
            output_record = {
                "input": query,
                "output": extract_requirements(query),
                "metadata": metadata,
            }
            dest.write(json.dumps(output_record, ensure_ascii=False) + "\n")
            processed += 1
    return {"processed": processed, "skipped_empty": skipped}


def main() -> None:
    parser = argparse.ArgumentParser(description="Structure natural-language CAD requirements.")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    result = process_dataset(args.input, args.output)
    print(json.dumps({**result, "output": str(args.output)}, indent=2))


if __name__ == "__main__":
    main()
"""
Stage A: Input preprocessing for the CAD filter.

Responsibilities:
- Normalise whitespace and case (preserving engineering values/units).
- Detect and reject empty / excessively long inputs.
- Expand common CAD abbreviations.
- Preserve numerical values, units, dimensions and mathematical expressions.
- Handle spelling variations.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

from .schemas import FilterConfig


# Common CAD abbreviation expansions (lowercase keys -> expanded form)
CAD_ABBREVIATIONS: dict[str, str] = {
    r"\bdia\b": "diameter",
    r"\bdia\.\b": "diameter",
    r"\bø\b": "diameter",
    r"\brad\b": "radius",
    r"\brad\.\b": "radius",
    r"\bthk\b": "thickness",
    r"\bthk\.\b": "thickness",
    r"\blgth\b": "length",
    r"\bwd\b": "width",
    r"\bht\b": "height",
    r"\bdep\b": "depth",
    r"\btol\b": "tolerance",
    r"\bmm\b": "millimeter",
    r"\bcm\b": "centimeter",
    r"\bm\b": "meter",
    r"\bstd\b": "standard",
    r"\bapprox\b": "approximately",
    r"\bapprox\.\b": "approximately",
    r"\bcad\b": "cad",
    r"\bfreecad\b": "freecad",
}

# Normalise repeated punctuation but preserve numbers, units, math symbols
_WS_COLLAPSE = re.compile(r"\s+")
_NON_PRINTABLE = re.compile(r"[\x00-\x1f\x7f-\x9f]")
_LEADING_TRAILING_WS = re.compile(r"^\s+|\s+$")


@dataclass
class PreprocessedInput:
    """Result of preprocessing a raw user query."""
    original: str
    normalized: str
    lowercase: str
    is_empty: bool
    is_too_long: bool
    max_length: int
    word_count: int
    contains_numbers: bool
    contains_units: bool
    warnings: list[str]


def preprocess(
    user_input: str,
    config: Optional[FilterConfig] = None,
) -> PreprocessedInput:
    """Clean and normalise a raw user query for downstream classification.

    Preserves numbers, units, dimensions, and mathematical expressions so the
    rule-based and semantic stages can still detect engineering parameters.
    """
    cfg = config or FilterConfig()
    original = user_input or ""
    warnings: list[str] = []

    # 1. Empty / whitespace-only detection
    stripped = original.strip()
    is_empty = len(stripped) == 0

    # 2. Length check on original input
    is_too_long = len(original) > cfg.max_input_length
    if is_too_long:
        warnings.append(f"Input length {len(original)} exceeds max {cfg.max_input_length}")

    if is_empty:
        return PreprocessedInput(
            original=original,
            normalized="",
            lowercase="",
            is_empty=True,
            is_too_long=is_too_long,
            max_length=cfg.max_input_length,
            word_count=0,
            contains_numbers=False,
            contains_units=False,
            warnings=warnings,
        )

    # 3. Remove non-printable characters
    cleaned = _NON_PRINTABLE.sub(" ", original)

    # 4. Expand common CAD abbreviations (word-boundary, case-insensitive)
    normalised = cleaned
    for pattern, replacement in CAD_ABBREVIATIONS.items():
        normalised = re.sub(pattern, replacement, normalised, flags=re.IGNORECASE)

    # 5. Collapse whitespace (preserve internal spacing around numbers/units)
    normalised = _WS_COLLAPSE.sub(" ", normalised).strip()

    lowercase = normalised.lower()
    word_count = len(lowercase.split())

    contains_numbers = bool(re.search(r"\d", normalised))
    # Detect common engineering unit tokens
    contains_units = bool(
        re.search(r"\b(mm|cm|m\b|millimeter|centimeter|meter|°|deg|diameter|radius)\b", lowercase)
    )

    return PreprocessedInput(
        original=original,
        normalized=normalised,
        lowercase=lowercase,
        is_empty=False,
        is_too_long=is_too_long,
        max_length=cfg.max_input_length,
        word_count=word_count,
        contains_numbers=contains_numbers,
        contains_units=contains_units,
        warnings=warnings,
    )


def is_acceptable(preprocessed: PreprocessedInput) -> tuple[bool, Optional[str]]:
    """Return (ok, reason) whether the preprocessed input can be classified."""
    if preprocessed.is_empty:
        return False, "Empty input provided."
    if preprocessed.is_too_long:
        return False, f"Input too long (>{preprocessed.max_length} chars)."
    return True, None

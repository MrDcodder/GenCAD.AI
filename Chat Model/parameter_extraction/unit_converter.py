"""
Unit conversion module for engineering parameter extraction.

Converts dimensions from various engineering units into a standard internal
unit (millimetres) while preserving the original value and unit for traceability.
"""

from __future__ import annotations

import re
from typing import Optional, Tuple

from .schemas import Unit, ParameterValue


# Conversion factors to millimetres
UNIT_TO_MM: dict[str, float] = {
    "mm": 1.0,
    "millimeter": 1.0,
    "millimetre": 1.0,
    "cm": 10.0,
    "centimeter": 10.0,
    "centimetre": 10.0,
    "m": 1000.0,
    "meter": 1000.0,
    "metre": 1000.0,
    "inch": 25.4,
    "inches": 25.4,
    "in": 25.4,
    "\"": 25.4,
    "degree": 1.0,  # degrees are not converted to mm; kept as-is
    "deg": 1.0,
    "°": 1.0,
}

# Reverse mapping: unit abbreviation -> canonical Unit enum
UNIT_TO_ENUM: dict[str, Unit] = {
    "mm": Unit.MM,
    "millimeter": Unit.MM,
    "millimetre": Unit.MM,
    "cm": Unit.CM,
    "centimeter": Unit.CM,
    "centimetre": Unit.CM,
    "m": Unit.M,
    "meter": Unit.M,
    "metre": Unit.M,
    "inch": Unit.INCH,
    "inches": Unit.INCH,
    "in": Unit.INCH,
    "\"": Unit.INCH,
    "degree": Unit.DEGREE,
    "deg": Unit.DEGREE,
    "°": Unit.DEGREE,
}

# Regex to match a number followed by an optional unit
# Handles: 50 mm, 5cm, 0.1 m, 2 inches, 25.4", etc.
DIMENSION_REGEX = re.compile(
    r"(-?\d+(?:\.\d+)?)\s*("  # number
    r"mm|cm|m|inch|inches|in|millimeter|centimeter|meter|"  # length units
    r"deg|degree|°|\"|')?"  # angle/quote units (optional)
    r"\b",
    re.IGNORECASE,
)


def normalize_unit(unit_str: str) -> Optional[Unit]:
    """Normalize a unit string to a Unit enum value.

    Returns None if the unit is unknown.
    """
    if unit_str is None:
        return None
    key = unit_str.strip().lower()
    return UNIT_TO_ENUM.get(key)


def to_mm(value: float, unit: Unit) -> float:
    """Convert a value from the given unit to millimetres.

    For angle units (degree), the value is returned unchanged since degrees
    are not length units.
    """
    if unit in (Unit.DEGREE,):
        return value
    factor = UNIT_TO_MM.get(unit.value.lower(), 1.0)
    return value * factor


def parse_dimension(text: str) -> Optional[Tuple[float, Optional[Unit], str]]:
    """Parse a dimension from text.

    Returns (value, unit, matched_text) or None if no dimension found.

    The unit may be None if no unit specifier is present.
    """
    if not text:
        return None

    match = DIMENSION_REGEX.search(text)
    if not match:
        return None

    try:
        value = float(match.group(1))
    except ValueError:
        return None

    unit_str = match.group(2) or ""
    unit = normalize_unit(unit_str) if unit_str else None
    matched_text = match.group(0)

    return value, unit, matched_text


def create_parameter_value(
    value: float,
    unit: Optional[Unit],
    config_default_unit: Unit = Unit.MM,
    allow_assumption: bool = False,
    source_span: Optional[str] = None,
) -> Optional[ParameterValue]:
    """Create a ParameterValue with unit conversion to mm.

    If unit is None and allow_assumption is False, returns None (unit required).
    If unit is None and allow_assumption is True, uses config_default_unit.
    """
    if unit is None:
        if not allow_assumption:
            return None
        unit = config_default_unit

    original_value = value
    original_unit = unit
    mm_value = to_mm(value, unit)

    return ParameterValue(
        value=mm_value,
        unit=unit,
        original_value=original_value,
        original_unit=original_unit,
        source_span=source_span,
    )


def extract_dimensions_from_text(
    text: str,
    config_default_unit: Unit = Unit.MM,
    allow_assumption: bool = False,
) -> list[ParameterValue]:
    """Extract all dimension ParameterValues from a text string.

    Returns a list of ParameterValue objects (all in mm internally).
    """
    results: list[ParameterValue] = []
    if not text:
        return results

    for match in DIMENSION_REGEX.finditer(text):
        try:
            value = float(match.group(1))
        except ValueError:
            continue

        unit_str = match.group(2) or ""
        unit = normalize_unit(unit_str) if unit_str else None
        matched_text = match.group(0)

        param = create_parameter_value(
            value=value,
            unit=unit,
            config_default_unit=config_default_unit,
            allow_assumption=allow_assumption,
            source_span=matched_text,
        )
        if param is not None:
            results.append(param)

    return results

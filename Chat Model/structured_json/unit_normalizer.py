"""
Unit normalisation module.

Converts dimensions from various engineering units into a standard internal
unit (millimetres) using deterministic Python functions.

Reuses conversion logic from parameter_extraction.unit_converter.
"""

from __future__ import annotations

from typing import Optional, Tuple

from parameter_extraction.unit_converter import (
    to_mm as _to_mm,
    normalize_unit as _normalize_unit,
    UNIT_TO_MM,
)
from parameter_extraction.schemas import Unit as PEUnit


# ---------------------------------------------------------------------------
# Standard units for the structured JSON representation
# ---------------------------------------------------------------------------

STANDARD_LENGTH_UNIT = "mm"
STANDARD_ANGLE_UNIT = "degree"

# Supported unit strings -> conversion factor to mm
UNIT_TO_MM: dict[str, float] = dict(UNIT_TO_MM)


def normalize_unit(unit_str: Optional[str]) -> Optional[str]:
    """Normalize a unit string to a canonical unit name.

    Returns "mm", "cm", "m", "inch", or "degree", or None if unknown.
    """
    if unit_str is None:
        return None
    pe_unit = _normalize_unit(unit_str)
    if pe_unit is None:
        return None
    return pe_unit.value


def to_standard_length(value: float, unit: Optional[str]) -> Optional[float]:
    """Convert a length value to millimetres.

    Returns the value in mm, or None if the unit is unknown.
    """
    if unit is None:
        return None
    pe_unit = _normalize_unit(unit)
    if pe_unit is None:
        return None
    return _to_mm(value, pe_unit)


def to_standard_angle(value: float, unit: Optional[str]) -> Optional[float]:
    """Convert an angle value to degrees.

    Returns the value in degrees, or None if the unit is unknown.
    Angles in degrees are returned unchanged.
    """
    if unit is None:
        return None
    pe_unit = _normalize_unit(unit)
    if pe_unit is None:
        return None
    # Degrees are kept as-is; radians would need conversion
    if pe_unit == PEUnit.DEGREE:
        return value
    return value


def is_length_unit(unit: Optional[str]) -> bool:
    """Check if a unit is a length unit (mm, cm, m, inch)."""
    if unit is None:
        return False
    pe_unit = _normalize_unit(unit)
    if pe_unit is None:
        return False
    return pe_unit in (PEUnit.MM, PEUnit.CM, PEUnit.M, PEUnit.INCH)


def is_angle_unit(unit: Optional[str]) -> bool:
    """Check if a unit is an angle unit (degree)."""
    if unit is None:
        return False
    pe_unit = _normalize_unit(unit)
    if pe_unit is None:
        return False
    return pe_unit == PEUnit.DEGREE


def format_unit_for_json(unit: Optional[str]) -> str:
    """Format a unit for inclusion in JSON output.

    Returns "mm" for None/unknown (default).
    """
    if unit is None:
        return STANDARD_LENGTH_UNIT
    normalized = normalize_unit(unit)
    if normalized is None:
        return STANDARD_LENGTH_UNIT
    return normalized

"""
Feature mapping module.

Converts extracted geometric features into the standardised StructuredFeature
representation. Supports holes, slots, pockets, fillets, chamfers, grooves,
steps, patterns, and cutouts.

Does NOT assume feature positions or orientations that are not specified.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Any

from .schemas import StructuredFeature, StructuredParameter
from .unit_normalizer import to_standard_length, format_unit_for_json


# ---------------------------------------------------------------------------
# Feature type mapping: input terminology -> canonical feature type
# ---------------------------------------------------------------------------

FEATURE_TYPE_MAP: Dict[str, str] = {
    "hole": "hole",
    "holes": "hole",
    "through hole": "hole",
    "blind hole": "hole",
    "mounting hole": "hole",
    "slot": "slot",
    "slots": "slot",
    "pocket": "pocket",
    "pockets": "pocket",
    "fillet": "fillet",
    "fillets": "fillet",
    "chamfer": "chamfer",
    "chamfers": "chamfer",
    "groove": "groove",
    "grooves": "groove",
    "step": "step",
    "steps": "step",
    "pattern": "pattern",
    "patterns": "pattern",
    "cutout": "cutout",
    "cut-out": "cutout",
}


def normalise_feature_type(raw_type: str) -> str:
    """Normalise a raw feature type string to canonical form."""
    key = raw_type.strip().lower()
    return FEATURE_TYPE_MAP.get(key, raw_type.strip().lower())


def map_feature(
    raw_feature: Dict[str, Any],
) -> Optional[StructuredFeature]:
    """Convert a raw feature dictionary to a StructuredFeature.

    Expects keys like: feature_type, parameters, count, positions,
    orientation, description.
    """
    if not raw_feature:
        return None

    feature_type = normalise_feature_type(
        raw_feature.get("feature_type", "unknown")
    )

    # Map parameters
    raw_params = raw_feature.get("parameters", {}) or {}
    parameters: Dict[str, StructuredParameter] = {}
    for pname, pval in raw_params.items():
        if isinstance(pval, dict):
            parameters[str(pname)] = StructuredParameter(
                value=pval.get("value", 0.0),
                unit=pval.get("unit", format_unit_for_json(None)),
                original_value=pval.get("original_value"),
                original_unit=pval.get("original_unit"),
                source_span=pval.get("source_span"),
            )
        elif isinstance(pval, (int, float)):
            parameters[str(pname)] = StructuredParameter(
                value=float(pval),
                unit=format_unit_for_json(None),
            )

    # Convert parameter values to standard units
    for pname, param in parameters.items():
        if param.unit and is_length_unit(param.unit):
            mm_value = to_standard_length(param.value, param.unit)
            if mm_value is not None:
                param.value = mm_value
                param.unit = format_unit_for_json(param.unit)

    return StructuredFeature(
        feature_type=feature_type,
        parameters=parameters,
        count=raw_feature.get("count"),
        positions=raw_feature.get("positions"),
        orientation=raw_feature.get("orientation"),
        description=raw_feature.get("description"),
    )


def map_features(
    raw_features: List[Dict[str, Any]],
) -> List[StructuredFeature]:
    """Convert a list of raw feature dictionaries to StructuredFeature list."""
    features: List[StructuredFeature] = []
    for raw_feature in raw_features or []:
        feature = map_feature(raw_feature)
        if feature is not None:
            features.append(feature)
    return features


def is_length_unit(unit: Optional[str]) -> bool:
    """Check if a unit is a length unit."""
    if unit is None:
        return False
    return unit.lower() in ("mm", "cm", "m", "millimeter", "centimeter", "meter", "inch", "inches", "in", '"')


def deduplicate_features(
    features: List[StructuredFeature],
) -> List[StructuredFeature]:
    """Remove duplicate features of the same type.

    Keeps the first occurrence of each feature type.
    """
    seen: set = set()
    result: List[StructuredFeature] = []
    for feature in features:
        if feature.feature_type not in seen:
            seen.add(feature.feature_type)
            result.append(feature)
    return result

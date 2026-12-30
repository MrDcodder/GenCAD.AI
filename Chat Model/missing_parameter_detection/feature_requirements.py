"""
Feature-level parameter requirements for the missing parameter detection module.

Defines the required and optional parameters for geometric features (holes, slots,
fillets, chamfers, hole patterns). These are used in addition to component-level
parameter requirements to detect incomplete feature definitions.

The feature registry is independent of the component registry and can be extended
without modifying the core detection algorithm.
"""

from __future__ import annotations

from typing import Dict, List, Optional

from .schemas import ComponentType
from .parameter_registry import ComponentDefinition


# ---------------------------------------------------------------------------
# Feature-level parameter requirements
# ---------------------------------------------------------------------------

# Detailed feature parameter requirements with descriptions
FEATURE_PARAMETER_DETAILS: Dict[str, Dict[str, object]] = {
    "hole": {
        "required": ["hole_diameter", "hole_position"],
        "optional": ["hole_depth"],
        "description": "Hole feature requires diameter, position, and optional depth.",
        "depth_rule": "hole_depth is required if the hole is not through-all.",
    },
    "slot": {
        "required": ["slot_length", "slot_width", "slot_position"],
        "optional": ["slot_depth"],
        "description": "Slot feature requires length, width, and position.",
        "depth_rule": "slot_depth is optional (defaults to through-all).",
    },
    "fillet": {
        "required": ["fillet_radius"],
        "optional": [],
        "description": "Fillet feature requires a radius value.",
    },
    "chamfer": {
        "required": ["chamfer_size"],
        "optional": [],
        "description": "Chamfer feature requires a size value.",
    },
    "pattern": {
        "required": [
            "hole_diameter",
            "hole_count",
            "pattern_arrangement",
            "pattern_spacing_or_radius",
            "pattern_position_or_reference",
        ],
        "optional": [],
        "description": "Hole pattern requires diameter, count, arrangement, spacing/radius, and position.",
    },
}


def get_feature_parameter_requirements(feature_type: str) -> Dict[str, List[str]]:
    """Get the required and optional parameter lists for a feature type.

    Returns a dict with 'required' and 'optional' keys.
    """
    details = FEATURE_PARAMETER_DETAILS.get(feature_type)
    if details is None:
        return {"required": [], "optional": []}
    return {
        "required": list(details["required"]),
        "optional": list(details.get("optional", [])),
    }


def is_feature_parameter_required(feature_type: str, param_name: str) -> bool:
    """Check if a specific parameter is required for a feature type."""
    details = FEATURE_PARAMETER_DETAILS.get(feature_type)
    if details is None:
        return False
    return param_name in details["required"]


def is_feature_parameter_optional(feature_type: str, param_name: str) -> bool:
    """Check if a specific parameter is optional for a feature type."""
    details = FEATURE_PARAMETER_DETAILS.get(feature_type)
    if details is None:
        return False
    return param_name in details.get("optional", [])


def check_feature_parameter_presence(
    feature_type: str,
    provided_params: Dict[str, object],
) -> Dict[str, List[str]]:
    """Check which feature parameters are present, missing, and optional.

    Returns a dict with 'present', 'missing', and 'optional' keys.
    """
    details = FEATURE_PARAMETER_DETAILS.get(feature_type)
    if details is None:
        return {"present": [], "missing": [], "optional": []}

    required = details.get("required", [])
    optional = details.get("optional", [])

    present: List[str] = []
    missing: List[str] = []
    optional_present: List[str] = []

    for param in required:
        if param in provided_params and provided_params[param] is not None:
            # Check it's a usable value (not empty string, not NaN, etc.)
            val = provided_params[param]
            if isinstance(val, (int, float)) and (isinstance(val, bool) or val == 0 or val != val):
                # NaN check or boolean-as-dimension check
                if isinstance(val, bool) or (isinstance(val, float) and val != val):
                    missing.append(param)
                else:
                    present.append(param)
            elif isinstance(val, str) and val.strip() == "":
                missing.append(param)
            else:
                present.append(param)
        else:
            missing.append(param)

    for param in optional:
        if param in provided_params and provided_params[param] is not None:
            val = provided_params[param]
            if isinstance(val, (int, float)) and (isinstance(val, bool) or val != val):
                pass  # skip invalid optional params
            elif isinstance(val, str) and val.strip() == "":
                pass  # skip empty optional params
            else:
                optional_present.append(param)

    return {
        "present": present,
        "missing": missing,
        "optional": optional_present,
    }
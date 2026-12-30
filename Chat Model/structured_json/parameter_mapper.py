"""
Parameter name normalisation module.

Standardises parameter names using a configurable mapping dictionary.
Maps various input terminologies to canonical parameter names.

Examples:
  OD, Outside diameter  -> outer_diameter
  ID, Inside diameter   -> inner_diameter
  Wall thickness        -> thickness
  Hole dia              -> hole_diameter

Does NOT merge parameters with different geometric meanings.
"""

from __future__ import annotations

from typing import Dict, Optional


# ---------------------------------------------------------------------------
# Parameter name mapping: input terminology -> canonical parameter name
# ---------------------------------------------------------------------------

PARAMETER_NAME_MAP: Dict[str, str] = {
    # Diameters
    "od": "outer_diameter",
    "outside diameter": "outer_diameter",
    "outer diameter": "outer_diameter",
    "id": "inner_diameter",
    "inside diameter": "inner_diameter",
    "inner diameter": "inner_diameter",
    "bore diameter": "inner_diameter",
    # Length / height / thickness (kept separate)
    "length": "length",
    "height": "height",
    "thickness": "thickness",
    "wall thickness": "thickness",
    "width": "width",
    "depth": "depth",
    # Radius
    "radius": "radius",
    "outer radius": "outer_radius",
    "inner radius": "inner_radius",
    # Hole parameters
    "hole dia": "hole_diameter",
    "hole diameter": "hole_diameter",
    "hole spacing": "hole_spacing",
    "hole count": "hole_count",
    "number of holes": "hole_count",
    # Shaft sections
    "sections": "sections",
    # Pocket parameters
    "pocket count": "pocket_count",
    "pocket dimensions": "pocket_dimensions",
    "pocket positions": "pocket_positions",
    # Bracket parameters
    "leg width": "leg_width",
    "leg_width": "leg_width",
    # Base parameters (prism)
    "base type": "base_type",
    "base_type": "base_type",
    "base dimension": "base_dimension",
    "base_dimension": "base_dimension",
    # Material / tolerance
    "material": "material",
    "tolerance": "tolerance",
}


def normalise_parameter_name(
    raw_name: str,
    parameter_map: Optional[Dict[str, str]] = None,
) -> Optional[str]:
    """Normalise a raw parameter name to its canonical form.

    Returns the canonical name, or None if no mapping exists.
    """
    if parameter_map is None:
        parameter_map = PARAMETER_NAME_MAP

    key = raw_name.strip().lower()
    return parameter_map.get(key)


def normalise_parameters(
    raw_parameters: Dict[str, Any],
    parameter_map: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Normalise all keys in a parameters dictionary.

    Returns a new dictionary with canonical parameter names.
    If multiple raw names map to the same canonical name, the last one wins
    (caller should detect conflicts beforehand).
    """
    if parameter_map is None:
        parameter_map = PARAMETER_NAME_MAP

    normalised: Dict[str, Any] = {}
    for raw_name, value in raw_parameters.items():
        canonical = normalise_parameter_name(raw_name, parameter_map)
        if canonical is None:
            # Keep unknown names as-is but flag them
            normalised[raw_name] = value
        else:
            normalised[canonical] = value
    return normalised


def is_known_parameter(param_name: str, parameter_map: Optional[Dict[str, str]] = None) -> bool:
    """Check if a parameter name is known (has a mapping or is already canonical)."""
    if parameter_map is None:
        parameter_map = PARAMETER_NAME_MAP

    key = param_name.strip().lower()
    # Check if it's a mapping key or already a canonical value
    if key in parameter_map:
        return True
    if key in set(parameter_map.values()):
        return True
    return False

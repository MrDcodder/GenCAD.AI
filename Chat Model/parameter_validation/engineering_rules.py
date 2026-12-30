"""
Stage C: Engineering Constraint Validation.

Validates relationships between parameters for each component type.
Uses a configurable rule registry — component-specific conditions are
not scattered throughout the codebase.

Pure deterministic validation — no LLM calls.
"""

from __future__ import annotations

from typing import List, Callable, Dict, Optional, Tuple

from structured_json.schemas import StandardComponentJSON
from structured_json.component_registry import (
    get_component_definition,
    get_required_parameters,
    is_supported_component,
)
from .schemas import ValidationError, ValidationWarning, Severity
from .error_handler import (
    invalid_geometric_relation_error,
    hole_larger_than_component_error,
    pocket_depth_incompatible_error,
    inconsistent_section_dimensions_error,
    missing_dimension_error,
    unsupported_component_type_error,
    thin_wall_warning,
    feature_near_boundary_warning,
)


# ---------------------------------------------------------------------------
# Component-specific validation rule functions
# Each returns (errors, warnings)
# ---------------------------------------------------------------------------

def _validate_box(
    json_obj: StandardComponentJSON,
) -> Tuple[List[ValidationError], List[ValidationWarning]]:
    """Validate a box component."""
    errors: List[ValidationError] = []
    warnings: List[ValidationWarning] = []
    params = json_obj.parameters or {}

    length = params.get("length")
    width = params.get("width")
    height = params.get("height")

    if length and length.value <= 0:
        errors.append(
            invalid_geometric_relation_error(
                parameter="length",
                message="Length must be positive.",
                provided_value=length.value,
                expected_value="> 0",
            )
        )
    if width and width.value <= 0:
        errors.append(
            invalid_geometric_relation_error(
                parameter="width",
                message="Width must be positive.",
                provided_value=width.value,
                expected_value="> 0",
            )
        )
    if height and height.value <= 0:
        errors.append(
            invalid_geometric_relation_error(
                parameter="height",
                message="Height must be positive.",
                provided_value=height.value,
                expected_value="> 0",
            )
        )

    return errors, warnings


def _validate_cylinder(
    json_obj: StandardComponentJSON,
) -> Tuple[List[ValidationError], List[ValidationWarning]]:
    """Validate a cylinder component."""
    errors: List[ValidationError] = []
    warnings: List[ValidationWarning] = []
    params = json_obj.parameters or {}

    diameter = params.get("diameter")
    height = params.get("height")

    if diameter and diameter.value <= 0:
        errors.append(
            invalid_geometric_relation_error(
                parameter="diameter",
                message="Diameter must be positive.",
                provided_value=diameter.value,
                expected_value="> 0",
            )
        )
    if height and height.value <= 0:
        errors.append(
            invalid_geometric_relation_error(
                parameter="height",
                message="Height must be positive.",
                provided_value=height.value,
                expected_value="> 0",
            )
        )

    return errors, warnings


def _validate_hollow_cylinder(
    json_obj: StandardComponentJSON,
) -> Tuple[List[ValidationError], List[ValidationWarning]]:
    """Validate a hollow cylinder component."""
    errors: List[ValidationError] = []
    warnings: List[ValidationWarning] = []
    params = json_obj.parameters or {}

    outer_diameter = params.get("outer_diameter")
    inner_diameter = params.get("inner_diameter")
    height = params.get("height")

    if outer_diameter and outer_diameter.value <= 0:
        errors.append(
            invalid_geometric_relation_error(
                parameter="outer_diameter",
                message="Outer diameter must be positive.",
                provided_value=outer_diameter.value,
                expected_value="> 0",
            )
        )
    if inner_diameter and inner_diameter.value <= 0:
        errors.append(
            invalid_geometric_relation_error(
                parameter="inner_diameter",
                message="Inner diameter must be positive.",
                provided_value=inner_diameter.value,
                expected_value="> 0",
            )
        )
    if height and height.value <= 0:
        errors.append(
            invalid_geometric_relation_error(
                parameter="height",
                message="Height must be positive.",
                provided_value=height.value,
                expected_value="> 0",
            )
        )

    # inner_diameter < outer_diameter
    if outer_diameter and inner_diameter:
        if inner_diameter.value >= outer_diameter.value:
            errors.append(
                invalid_geometric_relation_error(
                    parameter="inner_diameter",
                    message=(
                        f"Inner diameter ({inner_diameter.value} mm) must be "
                        f"smaller than outer diameter ({outer_diameter.value} mm)."
                    ),
                    provided_value=inner_diameter.value,
                    expected_value=f"< {outer_diameter.value}",
                )
            )
        else:
            # Wall thickness check
            wall_thickness = (outer_diameter.value - inner_diameter.value) / 2
            if wall_thickness < 0.5:
                warnings.append(
                    thin_wall_warning(
                        parameter="inner_diameter",
                        thickness=wall_thickness,
                        min_thickness=0.5,
                    )
                )

    return errors, warnings


def _validate_cone(
    json_obj: StandardComponentJSON,
) -> Tuple[List[ValidationError], List[ValidationWarning]]:
    """Validate a cone component."""
    errors: List[ValidationError] = []
    warnings: List[ValidationWarning] = []
    params = json_obj.parameters or {}

    base_diameter = params.get("base_diameter")
    height = params.get("height")
    top_diameter = params.get("top_diameter")

    if base_diameter and base_diameter.value <= 0:
        errors.append(
            invalid_geometric_relation_error(
                parameter="base_diameter",
                message="Base diameter must be positive.",
                provided_value=base_diameter.value,
                expected_value="> 0",
            )
        )
    if height and height.value <= 0:
        errors.append(
            invalid_geometric_relation_error(
                parameter="height",
                message="Height must be positive.",
                provided_value=height.value,
                expected_value="> 0",
            )
        )
    if top_diameter and top_diameter.value <= 0:
        errors.append(
            invalid_geometric_relation_error(
                parameter="top_diameter",
                message="Top diameter must be positive.",
                provided_value=top_diameter.value,
                expected_value="> 0",
            )
        )
    if top_diameter and base_diameter and top_diameter.value > base_diameter.value:
        warnings.append(
            ValidationWarning(
                warning_code="TOP_LARGER_THAN_BASE",
                parameter="top_diameter",
                message=(
                    f"Top diameter ({top_diameter.value} mm) is larger than "
                    f"base diameter ({base_diameter.value} mm), which is "
                    "unusual for a standard cone."
                ),
                severity=Severity.INFO,
                suggested_action="Verify the cone dimensions.",
            )
        )

    return errors, warnings


def _validate_sphere(
    json_obj: StandardComponentJSON,
) -> Tuple[List[ValidationError], List[ValidationWarning]]:
    """Validate a sphere component."""
    errors: List[ValidationError] = []
    warnings: List[ValidationWarning] = []
    params = json_obj.parameters or {}

    diameter = params.get("diameter")
    if diameter and diameter.value <= 0:
        errors.append(
            invalid_geometric_relation_error(
                parameter="diameter",
                message="Diameter must be positive.",
                provided_value=diameter.value,
                expected_value="> 0",
            )
        )

    return errors, warnings


def _validate_rectangular_plate(
    json_obj: StandardComponentJSON,
) -> Tuple[List[ValidationError], List[ValidationWarning]]:
    """Validate a rectangular plate component."""
    errors: List[ValidationError] = []
    warnings: List[ValidationWarning] = []
    params = json_obj.parameters or {}

    length = params.get("length")
    width = params.get("width")
    thickness = params.get("thickness")

    if length and length.value <= 0:
        errors.append(
            invalid_geometric_relation_error(
                parameter="length",
                message="Length must be positive.",
                provided_value=length.value,
                expected_value="> 0",
            )
        )
    if width and width.value <= 0:
        errors.append(
            invalid_geometric_relation_error(
                parameter="width",
                message="Width must be positive.",
                provided_value=width.value,
                expected_value="> 0",
            )
        )
    if thickness and thickness.value <= 0:
        errors.append(
            invalid_geometric_relation_error(
                parameter="thickness",
                message="Thickness must be positive.",
                provided_value=thickness.value,
                expected_value="> 0",
            )
        )

    return errors, warnings


def _validate_shaft(
    json_obj: StandardComponentJSON,
) -> Tuple[List[ValidationError], List[ValidationWarning]]:
    """Validate a shaft component."""
    errors: List[ValidationError] = []
    warnings: List[ValidationWarning] = []
    params = json_obj.parameters or {}

    diameter = params.get("diameter")
    length = params.get("length")

    if diameter and diameter.value <= 0:
        errors.append(
            invalid_geometric_relation_error(
                parameter="diameter",
                message="Diameter must be positive.",
                provided_value=diameter.value,
                expected_value="> 0",
            )
        )
    if length and length.value <= 0:
        errors.append(
            invalid_geometric_relation_error(
                parameter="length",
                message="Length must be positive.",
                provided_value=length.value,
                expected_value="> 0",
            )
        )

    return errors, warnings


def _validate_disc(
    json_obj: StandardComponentJSON,
) -> Tuple[List[ValidationError], List[ValidationWarning]]:
    """Validate a disc component."""
    errors: List[ValidationError] = []
    warnings: List[ValidationWarning] = []
    params = json_obj.parameters or {}

    diameter = params.get("diameter")
    thickness = params.get("thickness")

    if diameter and diameter.value <= 0:
        errors.append(
            invalid_geometric_relation_error(
                parameter="diameter",
                message="Diameter must be positive.",
                provided_value=diameter.value,
                expected_value="> 0",
            )
        )
    if thickness and thickness.value <= 0:
        errors.append(
            invalid_geometric_relation_error(
                parameter="thickness",
                message="Thickness must be positive.",
                provided_value=thickness.value,
                expected_value="> 0",
            )
        )

    return errors, warnings


def _validate_prism(
    json_obj: StandardComponentJSON,
) -> Tuple[List[ValidationError], List[ValidationWarning]]:
    """Validate a prism component."""
    errors: List[ValidationError] = []
    warnings: List[ValidationWarning] = []
    params = json_obj.parameters or {}

    base_dimension = params.get("base_dimension")
    height = params.get("height")

    if base_dimension and base_dimension.value <= 0:
        errors.append(
            invalid_geometric_relation_error(
                parameter="base_dimension",
                message="Base dimension must be positive.",
                provided_value=base_dimension.value,
                expected_value="> 0",
            )
        )
    if height and height.value <= 0:
        errors.append(
            invalid_geometric_relation_error(
                parameter="height",
                message="Height must be positive.",
                provided_value=height.value,
                expected_value="> 0",
            )
        )

    return errors, warnings


def _validate_plate_with_holes(
    json_obj: StandardComponentJSON,
) -> Tuple[List[ValidationError], List[ValidationWarning]]:
    """Validate a plate with holes component."""
    errors: List[ValidationError] = []
    warnings: List[ValidationWarning] = []
    params = json_obj.parameters or {}
    features = json_obj.features or []

    length = params.get("length")
    width = params.get("width")
    thickness = params.get("thickness")
    hole_diameter = params.get("hole_diameter")

    if length and length.value <= 0:
        errors.append(
            invalid_geometric_relation_error(
                parameter="length",
                message="Length must be positive.",
                provided_value=length.value,
                expected_value="> 0",
            )
        )
    if width and width.value <= 0:
        errors.append(
            invalid_geometric_relation_error(
                parameter="width",
                message="Width must be positive.",
                provided_value=width.value,
                expected_value="> 0",
            )
        )
    if thickness and thickness.value <= 0:
        errors.append(
            invalid_geometric_relation_error(
                parameter="thickness",
                message="Thickness must be positive.",
                provided_value=thickness.value,
                expected_value="> 0",
            )
        )
    if hole_diameter and hole_diameter.value <= 0:
        errors.append(
            invalid_geometric_relation_error(
                parameter="hole_diameter",
                message="Hole diameter must be positive.",
                provided_value=hole_diameter.value,
                expected_value="> 0",
            )
        )

    # hole_diameter <= min(length, width)
    if hole_diameter and length and width:
        min_dim = min(length.value, width.value)
        if hole_diameter.value > min_dim:
            errors.append(
                hole_larger_than_component_error(
                    parameter="hole_diameter",
                    hole_value=hole_diameter.value,
                    component_limit=min_dim,
                )
            )

    # Hole position validation
    hole_features = [f for f in features if f.feature_type == "hole"]
    for feature in hole_features:
        positions = feature.positions
        if positions is None:
            warnings.append(
                ValidationWarning(
                    warning_code="MISSING_HOLE_POSITIONS",
                    parameter="hole_positions",
                    message="Hole positions are not specified.",
                    severity=Severity.INFO,
                    suggested_action="Provide hole position coordinates.",
                )
            )
        else:
            for i, pos in enumerate(positions):
                if len(pos) >= 2:
                    x, y = pos[0], pos[1]
                    if length and (abs(x) > length.value / 2 + 1.0):
                        errors.append(
                            invalid_feature_position_error(
                                parameter=f"hole_positions[{i}]",
                                message=(
                                    f"Hole X position {x} mm is outside plate "
                                    f"length {length.value} mm."
                                ),
                                provided_value=pos,
                            )
                        )
                    if width and (abs(y) > width.value / 2 + 1.0):
                        errors.append(
                            invalid_feature_position_error(
                                parameter=f"hole_positions[{i}]",
                                message=(
                                    f"Hole Y position {y} mm is outside plate "
                                    f"width {width.value} mm."
                                ),
                                provided_value=pos,
                            )
                        )

    return errors, warnings


def _validate_cylinder_with_holes(
    json_obj: StandardComponentJSON,
) -> Tuple[List[ValidationError], List[ValidationWarning]]:
    """Validate a cylinder with holes component."""
    errors: List[ValidationError] = []
    warnings: List[ValidationWarning] = []
    params = json_obj.parameters or {}

    diameter = params.get("diameter")
    height = params.get("height")
    hole_diameter = params.get("hole_diameter")

    if diameter and diameter.value <= 0:
        errors.append(
            invalid_geometric_relation_error(
                parameter="diameter",
                message="Diameter must be positive.",
                provided_value=diameter.value,
                expected_value="> 0",
            )
        )
    if height and height.value <= 0:
        errors.append(
            invalid_geometric_relation_error(
                parameter="height",
                message="Height must be positive.",
                provided_value=height.value,
                expected_value="> 0",
            )
        )
    if hole_diameter and hole_diameter.value <= 0:
        errors.append(
            invalid_geometric_relation_error(
                parameter="hole_diameter",
                message="Hole diameter must be positive.",
                provided_value=hole_diameter.value,
                expected_value="> 0",
            )
        )

    # hole_diameter <= cylinder diameter
    if hole_diameter and diameter:
        if hole_diameter.value > diameter.value:
            errors.append(
                hole_larger_than_component_error(
                    parameter="hole_diameter",
                    hole_value=hole_diameter.value,
                    component_limit=diameter.value,
                )
            )

    return errors, warnings


def _validate_shaft_with_steps(
    json_obj: StandardComponentJSON,
) -> Tuple[List[ValidationError], List[ValidationWarning]]:
    """Validate a stepped shaft component."""
    errors: List[ValidationError] = []
    warnings: List[ValidationWarning] = []
    params = json_obj.parameters or {}

    sections = params.get("sections")
    if sections is None:
        errors.append(
            missing_dimension_error(parameter="sections")
        )
        return errors, warnings

    # sections should be a list of {diameter, length} dicts
    if not isinstance(sections.value, list):
        errors.append(
            inconsistent_section_dimensions_error(
                parameter="sections",
                message="Sections must be a list of {diameter, length} objects.",
            )
        )
        return errors, warnings

    sections_list = sections.value
    if not sections_list:
        errors.append(
            inconsistent_section_dimensions_error(
                parameter="sections",
                message="At least one section is required.",
            )
        )
        return errors, warnings

    for i, section in enumerate(sections_list):
        if not isinstance(section, dict):
            errors.append(
                inconsistent_section_dimensions_error(
                    parameter=f"sections[{i}]",
                    message="Each section must be an object.",
                )
            )
            continue
        sec_diameter = section.get("diameter")
        sec_length = section.get("length")
        if sec_diameter is not None and sec_diameter <= 0:
            errors.append(
                inconsistent_section_dimensions_error(
                    parameter=f"sections[{i}].diameter",
                    message="Section diameter must be positive.",
                    provided_value=sec_diameter,
                )
            )
        if sec_length is not None and sec_length <= 0:
            errors.append(
                inconsistent_section_dimensions_error(
                    parameter=f"sections[{i}].length",
                    message="Section length must be positive.",
                    provided_value=sec_length,
                )
            )

    return errors, warnings


def _validate_block_with_pockets(
    json_obj: StandardComponentJSON,
) -> Tuple[List[ValidationError], List[ValidationWarning]]:
    """Validate a block with pockets component."""
    errors: List[ValidationError] = []
    warnings: List[ValidationWarning] = []
    params = json_obj.parameters or {}

    length = params.get("length")
    width = params.get("width")
    thickness = params.get("thickness")
    pocket_count = params.get("pocket_count")

    if length and length.value <= 0:
        errors.append(
            invalid_geometric_relation_error(
                parameter="length",
                message="Length must be positive.",
                provided_value=length.value,
                expected_value="> 0",
            )
        )
    if width and width.value <= 0:
        errors.append(
            invalid_geometric_relation_error(
                parameter="width",
                message="Width must be positive.",
                provided_value=width.value,
                expected_value="> 0",
            )
        )
    if thickness and thickness.value <= 0:
        errors.append(
            invalid_geometric_relation_error(
                parameter="thickness",
                message="Thickness must be positive.",
                provided_value=thickness.value,
                expected_value="> 0",
            )
        )
    if pocket_count and pocket_count.value <= 0:
        errors.append(
            invalid_geometric_relation_error(
                parameter="pocket_count",
                message="Pocket count must be positive.",
                provided_value=pocket_count.value,
                expected_value="> 0",
            )
        )

    # Pocket depth compatibility
    pocket_features = [f for f in (json_obj.features or []) if f.feature_type == "pocket"]
    for feature in pocket_features:
        pocket_depth_param = feature.parameters.get("depth")
        if pocket_depth_param and thickness:
            if pocket_depth_param.value > thickness.value:
                errors.append(
                    pocket_depth_incompatible_error(
                        parameter="pocket_depth",
                        depth=pocket_depth_param.value,
                        thickness=thickness.value,
                    )
                )

    return errors, warnings


def _validate_mounting_plate(
    json_obj: StandardComponentJSON,
) -> Tuple[List[ValidationError], List[ValidationWarning]]:
    """Validate a mounting plate component."""
    errors: List[ValidationError] = []
    warnings: List[ValidationWarning] = []
    params = json_obj.parameters or {}

    length = params.get("length")
    width = params.get("width")
    thickness = params.get("thickness")
    hole_diameter = params.get("hole_diameter")

    if length and length.value <= 0:
        errors.append(
            invalid_geometric_relation_error(
                parameter="length",
                message="Length must be positive.",
                provided_value=length.value,
                expected_value="> 0",
            )
        )
    if width and width.value <= 0:
        errors.append(
            invalid_geometric_relation_error(
                parameter="width",
                message="Width must be positive.",
                provided_value=width.value,
                expected_value="> 0",
            )
        )
    if thickness and thickness.value <= 0:
        errors.append(
            invalid_geometric_relation_error(
                parameter="thickness",
                message="Thickness must be positive.",
                provided_value=thickness.value,
                expected_value="> 0",
            )
        )
    if hole_diameter and hole_diameter.value <= 0:
        errors.append(
            invalid_geometric_relation_error(
                parameter="hole_diameter",
                message="Hole diameter must be positive.",
                provided_value=hole_diameter.value,
                expected_value="> 0",
            )
        )

    # hole_diameter <= min(length, width)
    if hole_diameter and length and width:
        min_dim = min(length.value, width.value)
        if hole_diameter.value > min_dim:
            errors.append(
                hole_larger_than_component_error(
                    parameter="hole_diameter",
                    hole_value=hole_diameter.value,
                    component_limit=min_dim,
                )
            )

    return errors, warnings


def _validate_simple_mounting_bracket(
    json_obj: StandardComponentJSON,
) -> Tuple[List[ValidationError], List[ValidationWarning]]:
    """Validate a simple mounting bracket component."""
    errors: List[ValidationError] = []
    warnings: List[ValidationWarning] = []
    params = json_obj.parameters or {}

    length = params.get("length")
    width = params.get("width")
    thickness = params.get("thickness")
    leg_width = params.get("leg_width")
    hole_diameter = params.get("hole_diameter")

    if length and length.value <= 0:
        errors.append(
            invalid_geometric_relation_error(
                parameter="length",
                message="Length must be positive.",
                provided_value=length.value,
                expected_value="> 0",
            )
        )
    if width and width.value <= 0:
        errors.append(
            invalid_geometric_relation_error(
                parameter="width",
                message="Width must be positive.",
                provided_value=width.value,
                expected_value="> 0",
            )
        )
    if thickness and thickness.value <= 0:
        errors.append(
            invalid_geometric_relation_error(
                parameter="thickness",
                message="Thickness must be positive.",
                provided_value=thickness.value,
                expected_value="> 0",
            )
        )
    if leg_width and leg_width.value <= 0:
        errors.append(
            invalid_geometric_relation_error(
                parameter="leg_width",
                message="Leg width must be positive.",
                provided_value=leg_width.value,
                expected_value="> 0",
            )
        )
    if hole_diameter and hole_diameter.value <= 0:
        errors.append(
            invalid_geometric_relation_error(
                parameter="hole_diameter",
                message="Hole diameter must be positive.",
                provided_value=hole_diameter.value,
                expected_value="> 0",
            )
        )

    return errors, warnings


# ---------------------------------------------------------------------------
# Rule registry: component_type -> validation function
# ---------------------------------------------------------------------------

COMPONENT_VALIDATORS: Dict[str, Callable] = {
    "box": _validate_box,
    "cylinder": _validate_cylinder,
    "hollow_cylinder": _validate_hollow_cylinder,
    "cone": _validate_cone,
    "sphere": _validate_sphere,
    "rectangular_plate": _validate_rectangular_plate,
    "shaft": _validate_shaft,
    "disc": _validate_disc,
    "prism": _validate_prism,
    "plate_with_holes": _validate_plate_with_holes,
    "cylinder_with_holes": _validate_cylinder_with_holes,
    "shaft_with_steps": _validate_shaft_with_steps,
    "block_with_pockets": _validate_block_with_pockets,
    "mounting_plate": _validate_mounting_plate,
    "simple_mounting_bracket": _validate_simple_mounting_bracket,
}


class EngineeringValidator:
    """Validates engineering constraints for each component type."""

    def __init__(self):
        pass

    def validate(
        self,
        json_obj: StandardComponentJSON,
    ) -> tuple[List[ValidationError], List[ValidationWarning]]:
        """Run engineering constraint validation.

        Returns (errors, warnings).
        """
        errors: List[ValidationError] = []
        warnings: List[ValidationWarning] = []

        component_type = json_obj.component_type

        # Check if component is supported
        if not is_supported_component(component_type):
            errors.append(
                unsupported_component_type_error(component_type)
            )
            return errors, warnings

        # Run component-specific validator
        validator = COMPONENT_VALIDATORS.get(component_type)
        if validator:
            comp_errors, comp_warnings = validator(json_obj)
            errors.extend(comp_errors)
            warnings.extend(comp_warnings)

        return errors, warnings

"""
Engineering validation module for the parameter extraction module.

Performs engineering consistency checks on extracted parameters:
- Positive dimensions
- Geometric relationships (inner_diameter < outer_diameter, etc.)
- Feature parameter validity

Separate from structural validation (Pydantic schema conformance).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any

from .schemas import (
    ExtractedParameters,
    ComponentType,
    ParameterValue,
    GeometricFeature,
    FeatureType,
)


@dataclass
class EngineeringCheckResult:
    """Result of an engineering validation check."""
    passed: bool
    check_name: str
    message: str
    severity: str = "error"  # error, warning, info
    parameter: Optional[str] = None


@dataclass
class EngineeringValidationReport:
    """Full engineering validation report."""
    passed: bool
    checks: List[EngineeringCheckResult] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)

    def add_check(self, check: EngineeringCheckResult) -> None:
        self.checks.append(check)
        if not check.passed:
            if check.severity == "error":
                self.errors.append(check.message)
                self.passed = False
            else:
                self.warnings.append(check.message)


def _get_param(params: Dict[str, ParameterValue], name: str) -> Optional[float]:
    """Get a parameter value in mm, or None if not present."""
    p = params.get(name)
    if p is None:
        return None
    return p.value


def validate_positive_dimensions(
    params: Dict[str, ParameterValue],
    param_names: List[str],
) -> List[EngineeringCheckResult]:
    """Check that specified parameters are positive."""
    results: List[EngineeringCheckResult] = []
    for name in param_names:
        value = _get_param(params, name)
        if value is None:
            continue
        if value <= 0:
            results.append(
                EngineeringCheckResult(
                    passed=False,
                    check_name="positive_dimension",
                    message=f"Parameter '{name}' must be positive, got {value}.",
                    severity="error",
                    parameter=name,
                )
            )
        else:
            results.append(
                EngineeringCheckResult(
                    passed=True,
                    check_name="positive_dimension",
                    message=f"Parameter '{name}' is positive ({value} mm).",
                    parameter=name,
                )
            )
    return results


def validate_hollow_cylinder(params: Dict[str, ParameterValue]) -> List[EngineeringCheckResult]:
    """Validate hollow cylinder engineering constraints."""
    results: List[EngineeringCheckResult] = []
    outer = _get_param(params, "outer_diameter")
    inner = _get_param(params, "inner_diameter")
    height = _get_param(params, "height")

    # Positive dimensions
    results.extend(validate_positive_dimensions(
        params, ["outer_diameter", "inner_diameter", "height"]
    ))

    # inner_diameter < outer_diameter
    if outer is not None and inner is not None:
        if inner >= outer:
            results.append(
                EngineeringCheckResult(
                    passed=False,
                    check_name="hollow_cylinder_diameters",
                    message=f"inner_diameter ({inner} mm) must be less than outer_diameter ({outer} mm).",
                    severity="error",
                    parameter="inner_diameter",
                )
            )
        else:
            results.append(
                EngineeringCheckResult(
                    passed=True,
                    check_name="hollow_cylinder_diameters",
                    message=f"inner_diameter ({inner} mm) < outer_diameter ({outer} mm).",
                )
            )

    # Wall thickness check
    if outer is not None and inner is not None:
        wall_thickness = (outer - inner) / 2
        if wall_thickness < 1.0:
            results.append(
                EngineeringCheckResult(
                    passed=False,
                    check_name="hollow_cylinder_wall_thickness",
                    message=f"Wall thickness ({wall_thickness:.2f} mm) is below 1 mm minimum.",
                    severity="warning",
                    parameter="inner_diameter",
                )
            )

    return results


def validate_plate_with_holes(params: Dict[str, ParameterValue]) -> List[EngineeringCheckResult]:
    """Validate plate with holes engineering constraints."""
    results: List[EngineeringCheckResult] = []
    results.extend(validate_positive_dimensions(
        params, ["length", "width", "thickness", "hole_diameter"]
    ))

    length = _get_param(params, "length")
    width = _get_param(params, "width")
    hole_diameter = _get_param(params, "hole_diameter")

    if hole_diameter is not None and length is not None and width is not None:
        min_dim = min(length, width)
        if hole_diameter > min_dim:
            results.append(
                EngineeringCheckResult(
                    passed=False,
                    check_name="plate_hole_diameter",
                    message=f"hole_diameter ({hole_diameter} mm) exceeds minimum plate dimension ({min_dim} mm).",
                    severity="error",
                    parameter="hole_diameter",
                )
            )

    return results


def validate_shaft_with_steps(params: Dict[str, ParameterValue]) -> List[EngineeringCheckResult]:
    """Validate stepped shaft engineering constraints."""
    results: List[EngineeringCheckResult] = []
    # Sections should be a list of {diameter, length} pairs
    sections_param = params.get("sections")
    if sections_param is None:
        return results

    # sections value might be a list embedded in the parameter
    # This is a structural check; detailed section validation happens in planning
    return results


def validate_cone(params: Dict[str, ParameterValue]) -> List[EngineeringCheckResult]:
    """Validate cone engineering constraints."""
    results: List[EngineeringCheckResult] = []
    results.extend(validate_positive_dimensions(
        params, ["base_diameter", "height"]
    ))
    top_diameter = _get_param(params, "top_diameter")
    base_diameter = _get_param(params, "base_diameter")
    if top_diameter is not None and base_diameter is not None:
        if top_diameter > base_diameter:
            results.append(
                EngineeringCheckResult(
                    passed=False,
                    check_name="cone_diameters",
                    message=f"top_diameter ({top_diameter} mm) should not exceed base_diameter ({base_diameter} mm) for a standard cone.",
                    severity="warning",
                    parameter="top_diameter",
                )
            )
    return results


# Component-specific validators
COMPONENT_VALIDATORS: Dict[ComponentType, callable] = {
    ComponentType.HOLLOW_CYLINDER: validate_hollow_cylinder,
    ComponentType.PLATE_WITH_HOLES: validate_plate_with_holes,
    ComponentType.CYLINDER_WITH_HOLES: validate_plate_with_holes,
    ComponentType.MOUNTING_PLATE: validate_plate_with_holes,
    ComponentType.SHAFT_WITH_STEPS: validate_shaft_with_steps,
    ComponentType.CONE: validate_cone,
}


def validate_component_parameters(
    component_type: ComponentType,
    params: Dict[str, ParameterValue],
    required_parameters: List[str],
) -> EngineeringValidationReport:
    """Run engineering validation for a component type.

    Returns a report with passed/failed checks.
    """
    report = EngineeringValidationReport(passed=True)

    # Check required parameters are present
    missing = [p for p in required_parameters if p not in params]
    for p in missing:
        report.add_check(
            EngineeringCheckResult(
                passed=False,
                check_name="missing_required_parameter",
                message=f"Required parameter '{p}' is missing.",
                severity="error",
                parameter=p,
            )
        )

    # Positive dimensions for all present parameters
    for check in validate_positive_dimensions(params, list(params.keys())):
        report.add_check(check)

    # Component-specific checks
    validator = COMPONENT_VALIDATORS.get(component_type)
    if validator:
        for check in validator(params):
            report.add_check(check)

    return report


def validate_features(features: List[GeometricFeature]) -> EngineeringValidationReport:
    """Validate geometric features."""
    report = EngineeringValidationReport(passed=True)

    for feature in features:
        # Check feature parameters are positive
        for pname, pval in feature.parameters.items():
            if pval.value is not None and pval.value <= 0:
                report.add_check(
                    EngineeringCheckResult(
                        passed=False,
                        check_name="feature_positive_dimension",
                        message=f"Feature '{feature.feature_type.value}' parameter '{pname}' must be positive, got {pval.value}.",
                        severity="error",
                        parameter=pname,
                    )
                )

    return report


def validate_extraction(
    extracted: ExtractedParameters,
    required_parameters: List[str],
) -> EngineeringValidationReport:
    """Full engineering validation of an extraction result.

    Combines component parameter validation and feature validation.
    """
    report = validate_component_parameters(
        extracted.component_type,
        extracted.parameters,
        required_parameters,
    )

    feature_report = validate_features(extracted.features)
    report.checks.extend(feature_report.checks)
    report.errors.extend(feature_report.errors)
    report.warnings.extend(feature_report.warnings)
    if not feature_report.passed:
        report.passed = False

    return report

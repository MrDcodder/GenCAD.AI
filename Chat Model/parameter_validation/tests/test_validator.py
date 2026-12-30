"""Unit tests for the parameter validation module."""

from __future__ import annotations

from typing import Optional

import pytest

from structured_json.schemas import (
    StandardComponentJSON,
    StructuredParameter,
    StructuredFeature,
    AmbiguityDetail,
    GenerationStatus,
    JSONSchemaVersion,
)
from parameter_validation.schemas import (
    ValidationResult,
    ValidationStatus,
    CADReadiness,
    Severity,
    ErrorCode,
    ValidationConfig,
)
from parameter_validation.error_handler import (
    make_error,
    make_warning,
    negative_dimension_error,
    zero_dimension_error,
    invalid_geometric_relation_error,
    hole_larger_than_component_error,
    pocket_depth_incompatible_error,
    missing_dimension_error,
    unsupported_component_type_error,
    thin_wall_warning,
)
from parameter_validation.structural_validator import StructuralValidator
from parameter_validation.parameter_validator import ParameterValidator
from parameter_validation.engineering_rules import EngineeringValidator
from parameter_validation.feature_validator import FeatureValidator
from parameter_validation.readiness_checker import ReadinessChecker
from parameter_validation.validator import (
    ParameterValidator,
    validate_component_json,
    get_default_validator,
)


# ------------------------------------------------------------------
# Helper to build a valid StandardComponentJSON
# ------------------------------------------------------------------
def _make_json(
    component_type: str = "cylinder",
    status: GenerationStatus = GenerationStatus.SUCCESS,
    parameters: Optional[dict] = None,
    features: Optional[list] = None,
    missing_parameters: Optional[list] = None,
    ambiguities: Optional[list] = None,
    component_id: str = "component_test",
) -> StandardComponentJSON:
    """Build a StandardComponentJSON for testing."""
    return StandardComponentJSON(
        schema_version=JSONSchemaVersion.V1_0,
        component_id=component_id,
        component_type=component_type,
        status=status,
        units={"length": "mm", "angle": "degree"},
        parameters=parameters or {},
        features=features or [],
        missing_parameters=missing_parameters or [],
        ambiguities=ambiguities or [],
        assumptions=[],
        metadata={"source": "test"},
    )


def _make_param(value: float, unit: str = "mm") -> StructuredParameter:
    return StructuredParameter(value=value, unit=unit)


# ------------------------------------------------------------------
# Schema tests
# ------------------------------------------------------------------
def test_validation_result_creation():
    result = ValidationResult(
        validation_status=ValidationStatus.VALID,
        cad_readiness=CADReadiness.READY,
        component_type="cylinder",
        validation_summary="All checks passed.",
    )
    assert result.validation_status == ValidationStatus.VALID
    assert result.cad_readiness == CADReadiness.READY
    assert result.component_type == "cylinder"


def test_validation_result_invalid_with_errors_fails():
    """VALID status cannot have errors."""
    with pytest.raises(Exception):
        ValidationResult(
            validation_status=ValidationStatus.VALID,
            cad_readiness=CADReadiness.READY,
            component_type="cylinder",
            errors=[make_error(ErrorCode.NEGATIVE_DIMENSION, "test", parameter="x")],
            validation_summary="test",
        )


def test_error_codes():
    assert ErrorCode.NEGATIVE_DIMENSION == "NEGATIVE_DIMENSION"
    assert ErrorCode.INVALID_GEOMETRIC_RELATION == "INVALID_GEOMETRIC_RELATION"
    assert ErrorCode.MISSING_DIMENSION == "MISSING_DIMENSION"


# ------------------------------------------------------------------
# Error handler tests
# ------------------------------------------------------------------
def test_make_error():
    err = make_error(
        ErrorCode.NEGATIVE_DIMENSION,
        "Dimension must be positive.",
        parameter="length",
        provided_value=-5.0,
    )
    assert err.error_code == ErrorCode.NEGATIVE_DIMENSION
    assert err.parameter == "length"
    assert err.provided_value == -5.0


def test_negative_dimension_error():
    err = negative_dimension_error("length", -10.0)
    assert err.error_code == ErrorCode.NEGATIVE_DIMENSION
    assert "length" in err.message


def test_zero_dimension_error():
    err = zero_dimension_error("height", 0.0)
    assert err.error_code == ErrorCode.ZERO_DIMENSION


def test_invalid_geometric_relation_error():
    err = invalid_geometric_relation_error(
        "inner_diameter",
        "Inner diameter must be smaller than outer diameter.",
        provided_value=50.0,
        expected_value="< 30.0",
    )
    assert err.error_code == ErrorCode.INVALID_GEOMETRIC_RELATION


def test_hole_larger_than_component_error():
    err = hole_larger_than_component_error("hole_diameter", 60.0, 50.0)
    assert err.error_code == ErrorCode.HOLE_LARGER_THAN_COMPONENT


def test_pocket_depth_incompatible_error():
    err = pocket_depth_incompatible_error("pocket_depth", 15.0, 10.0)
    assert err.error_code == ErrorCode.POCKET_DEPTH_INCOMPATIBLE


def test_missing_dimension_error():
    err = missing_dimension_error("height")
    assert err.error_code == ErrorCode.MISSING_DIMENSION


def test_unsupported_component_type_error():
    err = unsupported_component_type_error("spaceship")
    assert err.error_code == ErrorCode.UNSUPPORTED_COMPONENT_TYPE


def test_thin_wall_warning():
    warn = thin_wall_warning("thickness", 0.2, 0.5)
    assert warn.warning_code == "THIN_WALL"
    assert warn.severity == Severity.WARNING


# ------------------------------------------------------------------
# Structural validator tests
# ------------------------------------------------------------------
def test_structural_validator_valid_json():
    json_obj = _make_json(
        "cylinder",
        parameters={
            "diameter": _make_param(40.0),
            "height": _make_param(80.0),
        },
    )
    validator = StructuralValidator()
    errors, warnings = validator.validate(json_obj)
    assert len(errors) == 0


def test_structural_validator_bad_schema_version():
    json_obj = _make_json("cylinder")
    json_obj.schema_version = "2.0"  # type: ignore[assignment]
    validator = StructuralValidator()
    errors, _ = validator.validate(json_obj)
    assert any(e.error_code == ErrorCode.UNSUPPORTED_SCHEMA_VERSION for e in errors)


def test_structural_validator_non_numeric_dimension():
    """String value used as dimension should be rejected by Pydantic at model construction."""
    import pydantic
    with pytest.raises(pydantic.ValidationError):
        StructuredParameter(value="large", unit="mm")  # type: ignore[arg-type]


def test_structural_validator_infinite_value():
    """Infinite value should be rejected."""
    json_obj = _make_json(
        "cylinder",
        parameters={
            "diameter": StructuredParameter(value=float("inf"), unit="mm"),  # type: ignore[arg-type]
            "height": _make_param(80.0),
        },
    )
    validator = StructuralValidator()
    errors, _ = validator.validate(json_obj)
    assert any(e.error_code == ErrorCode.INVALID_NUMERICAL_VALUE for e in errors)


# ------------------------------------------------------------------
# Parameter validator tests
# ------------------------------------------------------------------
def test_parameter_validator_positive_dimensions():
    json_obj = _make_json(
        "cylinder",
        parameters={
            "diameter": _make_param(40.0),
            "height": _make_param(80.0),
        },
    )
    validator = ParameterValidator()
    result = validator.validate(json_obj)
    assert len(result.errors) == 0


def test_parameter_validator_negative_dimension():
    json_obj = _make_json(
        "cylinder",
        parameters={
            "diameter": _make_param(-40.0),
            "height": _make_param(80.0),
        },
    )
    validator = ParameterValidator()
    result = validator.validate(json_obj)
    assert any(e.error_code == ErrorCode.NEGATIVE_DIMENSION for e in result.errors)


def test_parameter_validator_zero_dimension():
    json_obj = _make_json(
        "cylinder",
        parameters={
            "diameter": _make_param(0.0),
            "height": _make_param(80.0),
        },
    )
    validator = ParameterValidator()
    result = validator.validate(json_obj)
    assert any(e.error_code == ErrorCode.ZERO_DIMENSION for e in result.errors)


def test_parameter_validator_unknown_unit():
    json_obj = _make_json(
        "cylinder",
        parameters={
            "diameter": _make_param(40.0, unit="furlongs"),
            "height": _make_param(80.0),
        },
    )
    validator = ParameterValidator()
    result = validator.validate(json_obj)
    assert any(e.error_code == ErrorCode.UNKNOWN_UNIT for e in result.errors)


# ------------------------------------------------------------------
# Engineering rules tests
# ------------------------------------------------------------------
def test_engineering_validator_hollow_cylinder_valid():
    json_obj = _make_json(
        "hollow_cylinder",
        parameters={
            "outer_diameter": _make_param(50.0),
            "inner_diameter": _make_param(30.0),
            "height": _make_param(100.0),
        },
    )
    validator = EngineeringValidator()
    errors, _ = validator.validate(json_obj)
    assert len(errors) == 0


def test_engineering_validator_hollow_cylinder_inner_larger():
    json_obj = _make_json(
        "hollow_cylinder",
        parameters={
            "outer_diameter": _make_param(30.0),
            "inner_diameter": _make_param(50.0),
            "height": _make_param(100.0),
        },
    )
    validator = EngineeringValidator()
    errors, _ = validator.validate(json_obj)
    assert any(
        e.error_code == ErrorCode.INVALID_GEOMETRIC_RELATION for e in errors
    )


def test_engineering_validator_plate_with_holes_hole_too_large():
    json_obj = _make_json(
        "plate_with_holes",
        parameters={
            "length": _make_param(100.0),
            "width": _make_param(60.0),
            "thickness": _make_param(10.0),
            "hole_count": _make_param(4),
            "hole_diameter": _make_param(80.0),  # larger than min(100,60)=60
        },
    )
    validator = EngineeringValidator()
    errors, _ = validator.validate(json_obj)
    assert any(
        e.error_code == ErrorCode.HOLE_LARGER_THAN_COMPONENT for e in errors
    )


def test_engineering_validator_unsupported_component():
    json_obj = _make_json("spaceship")
    validator = EngineeringValidator()
    errors, _ = validator.validate(json_obj)
    assert any(
        e.error_code == ErrorCode.UNSUPPORTED_COMPONENT_TYPE for e in errors
    )


# ------------------------------------------------------------------
# Feature validator tests
# ------------------------------------------------------------------
def test_feature_validator_valid_hole():
    json_obj = _make_json(
        "plate_with_holes",
        parameters={
            "length": _make_param(100.0),
            "width": _make_param(60.0),
            "thickness": _make_param(10.0),
            "hole_count": _make_param(4),
            "hole_diameter": _make_param(8.0),
        },
        features=[
            StructuredFeature(
                feature_type="hole",
                parameters={"diameter": _make_param(8.0)},
                count=4,
                positions=[[-40.0, -30.0, 0.0], [40.0, -30.0, 0.0]],
            )
        ],
    )
    validator = FeatureValidator()
    errors, _ = validator.validate(json_obj)
    assert len(errors) == 0


def test_feature_validator_unsupported_feature_type():
    json_obj = _make_json(
        "cylinder",
        features=[
            StructuredFeature(
                feature_type="texture",  # type: ignore[arg-type]
                parameters={},
            )
        ],
    )
    validator = FeatureValidator()
    errors, _ = validator.validate(json_obj)
    assert any(
        e.error_code == ErrorCode.UNSUPPORTED_FEATURE_TYPE for e in errors
    )


# ------------------------------------------------------------------
# Readiness checker tests
# ------------------------------------------------------------------
def test_readiness_checker_valid():
    json_obj = _make_json(
        "cylinder",
        parameters={"diameter": _make_param(40.0), "height": _make_param(80.0)},
    )
    checker = ReadinessChecker()
    result = checker.check(
        json_obj=json_obj,
        errors=[],
        warnings=[],
        missing_parameters=[],
        failed_constraints=[],
    )
    assert result.validation_status == ValidationStatus.VALID
    assert result.cad_readiness == CADReadiness.READY


def test_readiness_checker_incomplete():
    json_obj = _make_json(
        "cylinder",
        parameters={"diameter": _make_param(40.0)},  # missing height
    )
    checker = ReadinessChecker()
    result = checker.check(
        json_obj=json_obj,
        errors=[],
        warnings=[],
        missing_parameters=["height"],
        failed_constraints=[],
    )
    assert result.validation_status == ValidationStatus.INCOMPLETE
    assert result.cad_readiness == CADReadiness.NOT_READY


def test_readiness_checker_invalid():
    json_obj = _make_json("cylinder")
    err = negative_dimension_error("diameter", -10.0)
    checker = ReadinessChecker()
    result = checker.check(
        json_obj=json_obj,
        errors=[err],
        warnings=[],
        missing_parameters=[],
        failed_constraints=[],
    )
    assert result.validation_status == ValidationStatus.INVALID
    assert result.cad_readiness == CADReadiness.NOT_READY


# ------------------------------------------------------------------
# Main validator tests
# ------------------------------------------------------------------
def test_validator_valid_cylinder():
    json_obj = _make_json(
        "cylinder",
        parameters={"diameter": _make_param(40.0), "height": _make_param(80.0)},
    )
    validator = ParameterValidator()
    result = validator.validate(json_obj)
    assert result.validation_status == ValidationStatus.VALID
    assert result.cad_readiness == CADReadiness.READY


def test_validator_invalid_negative_dimension():
    json_obj = _make_json(
        "cylinder",
        parameters={"diameter": _make_param(-40.0), "height": _make_param(80.0)},
    )
    validator = ParameterValidator()
    result = validator.validate(json_obj)
    assert result.validation_status == ValidationStatus.INVALID
    assert result.cad_readiness == CADReadiness.NOT_READY


def test_validator_incomplete_missing_params():
    json_obj = _make_json(
        "hollow_cylinder",
        parameters={"outer_diameter": _make_param(50.0)},  # missing inner_diameter, height
    )
    validator = ParameterValidator()
    result = validator.validate(json_obj)
    assert result.validation_status == ValidationStatus.INCOMPLETE
    assert result.cad_readiness == CADReadiness.NOT_READY


def test_validator_unsupported_component():
    json_obj = _make_json("spaceship")
    validator = ParameterValidator()
    result = validator.validate(json_obj)
    assert result.validation_status == ValidationStatus.UNSUPPORTED
    assert result.cad_readiness == CADReadiness.NOT_READY


def test_validator_hollow_cylinder_inner_larger():
    json_obj = _make_json(
        "hollow_cylinder",
        parameters={
            "outer_diameter": _make_param(30.0),
            "inner_diameter": _make_param(50.0),
            "height": _make_param(100.0),
        },
    )
    validator = ParameterValidator()
    result = validator.validate(json_obj)
    assert result.validation_status == ValidationStatus.INVALID
    assert any(
        "inner diameter" in fc.lower() or "outer_diameter" in fc.lower()
        for fc in result.failed_constraints
    )


def test_convenience_validate_component_json():
    json_obj = _make_json(
        "box",
        parameters={
            "length": _make_param(100.0),
            "width": _make_param(80.0),
            "height": _make_param(10.0),
        },
    )
    result = validate_component_json(json_obj)
    assert result.validation_status == ValidationStatus.VALID
    assert result.cad_readiness == CADReadiness.READY


def test_validator_stats():
    validator = ParameterValidator()
    stats = validator.get_stats()
    assert "total_calls" in stats
    assert "valid_count" in stats
    assert "invalid_count" in stats
    assert "incomplete_count" in stats


def test_get_default_validator_singleton():
    v1 = get_default_validator()
    v2 = get_default_validator()
    assert v1 is v2


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

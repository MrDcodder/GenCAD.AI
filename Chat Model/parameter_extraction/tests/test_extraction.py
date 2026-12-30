"""Unit tests for the parameter extraction module."""

from __future__ import annotations

import pytest

from parameter_extraction.schemas import (
    ExtractionStatus,
    ComponentType,
    ParameterValue,
    GeometricFeature,
    ExtractedParameters,
    Unit,
    ExtractorConfig,
)
from parameter_extraction.component_registry import (
    get_required_parameters,
    is_supported_component,
    resolve_component_type,
    list_supported_components,
    COMPONENT_REGISTRY,
)
from parameter_extraction.unit_converter import (
    to_mm,
    normalize_unit,
    parse_dimension,
    create_parameter_value,
    extract_dimensions_from_text,
    UNIT_TO_MM,
)
from parameter_extraction.response_parser import (
    strip_markdown,
    extract_json_object,
    parse_extraction_output,
)
from parameter_extraction.engineering_checks import (
    validate_positive_dimensions,
    validate_hollow_cylinder,
    validate_plate_with_holes,
    validate_component_parameters,
    validate_extraction,
    EngineeringValidationReport,
)
from parameter_extraction.context_handler import (
    SessionContext,
    ContextHandler,
    get_default_context_handler,
)


# ------------------------------------------------------------------
# Schema tests
# ------------------------------------------------------------------
def test_parameter_value_creation():
    pv = ParameterValue(value=50.0, unit=Unit.MM, original_value=5.0, original_unit=Unit.CM)
    assert pv.value == 50.0
    assert pv.unit == Unit.MM
    assert pv.original_value == 5.0
    assert pv.original_unit == Unit.CM


def test_extracted_parameters_defaults():
    ep = ExtractedParameters(
        component_type=ComponentType.RECTANGULAR_PLATE,
        status=ExtractionStatus.COMPLETE,
    )
    assert ep.component_type == ComponentType.RECTANGULAR_PLATE
    assert ep.status == ExtractionStatus.COMPLETE
    assert ep.unit == Unit.MM
    assert ep.parameters == {}
    assert ep.features == []
    assert ep.missing_parameters == []
    assert ep.ambiguities == []
    assert ep.assumptions == []


# ------------------------------------------------------------------
# Component registry tests
# ------------------------------------------------------------------
def test_get_required_parameters_hollow_cylinder():
    req = get_required_parameters(ComponentType.HOLLOW_CYLINDER)
    assert "outer_diameter" in req
    assert "inner_diameter" in req
    assert "height" in req


def test_get_required_parameters_box():
    req = get_required_parameters(ComponentType.BOX)
    assert "length" in req
    assert "width" in req
    assert "height" in req


def test_is_supported_component():
    assert is_supported_component(ComponentType.CYLINDER) is True
    # UNSUPPORTED is not in the component registry (it's a status, not a buildable component)
    assert is_supported_component(ComponentType.UNSUPPORTED) is False


def test_resolve_component_type_synonyms():
    assert resolve_component_type("tube") == ComponentType.HOLLOW_CYLINDER
    assert resolve_component_type("sleeve") == ComponentType.HOLLOW_CYLINDER
    assert resolve_component_type("spacer") == ComponentType.HOLLOW_CYLINDER
    assert resolve_component_type("bush") == ComponentType.HOLLOW_CYLINDER
    assert resolve_component_type("plate") == ComponentType.RECTANGULAR_PLATE
    assert resolve_component_type("l-bracket") == ComponentType.SIMPLE_MOUNTING_BRACKET
    assert resolve_component_type("unknown_thing") is None


def test_list_supported_components():
    comps = list_supported_components()
    assert ComponentType.CYLINDER in comps
    assert ComponentType.BOX in comps
    assert len(comps) >= 15


# ------------------------------------------------------------------
# Unit converter tests
# ------------------------------------------------------------------
def test_to_mm_conversions():
    assert to_mm(50, Unit.MM) == 50.0
    assert to_mm(5, Unit.CM) == 50.0
    assert to_mm(0.1, Unit.M) == 100.0
    assert to_mm(2, Unit.INCH) == 50.8
    assert to_mm(90, Unit.DEGREE) == 90.0  # angles unchanged


def test_normalize_unit():
    assert normalize_unit("mm") == Unit.MM
    assert normalize_unit("CM") == Unit.CM
    assert normalize_unit("inch") == Unit.INCH
    assert normalize_unit("unknown") is None


def test_parse_dimension():
    result = parse_dimension("50 mm")
    assert result is not None
    value, unit, matched = result
    assert value == 50.0
    assert unit == Unit.MM

    result = parse_dimension("5 cm")
    assert result is not None
    value, unit, matched = result
    assert value == 5.0
    assert unit == Unit.CM

    result = parse_dimension("no dimension here")
    assert result is None


def test_create_parameter_value_with_unit():
    pv = create_parameter_value(5.0, Unit.CM, allow_assumption=False)
    assert pv is not None
    assert pv.value == 50.0  # converted to mm
    assert pv.unit == Unit.CM
    assert pv.original_value == 5.0


def test_create_parameter_value_no_unit_no_assumption():
    pv = create_parameter_value(50.0, None, allow_assumption=False)
    assert pv is None


def test_create_parameter_value_no_unit_with_assumption():
    pv = create_parameter_value(50.0, None, allow_assumption=True, config_default_unit=Unit.MM)
    assert pv is not None
    assert pv.value == 50.0


def test_extract_dimensions_from_text():
    params = extract_dimensions_from_text("100 mm by 60 mm plate")
    assert len(params) == 2
    assert params[0].value == 100.0
    assert params[1].value == 60.0


# ------------------------------------------------------------------
# Response parser tests
# ------------------------------------------------------------------
def test_strip_markdown():
    text = "```json\n{\"key\": \"value\"}\n```"
    result = strip_markdown(text)
    assert "```" not in result
    assert '"key"' in result


def test_extract_json_object():
    text = 'Some text {"component_type": "cylinder", "status": "complete"} more text'
    result = extract_json_object(text)
    assert result is not None
    assert result["component_type"] == "cylinder"
    assert result["status"] == "complete"


def test_extract_json_object_no_json():
    result = extract_json_object("no json here at all")
    assert result is None


def test_parse_extraction_output_valid():
    raw = '{"component_type": "cylinder", "status": "complete", "unit": "mm", "parameters": {"diameter": {"value": 40.0, "unit": "mm"}, "height": {"value": 80.0, "unit": "mm"}}, "features": [], "missing_parameters": [], "ambiguities": [], "assumptions": []}'
    result = parse_extraction_output(raw, "Create a cylinder 40mm diameter 80mm height")
    assert result.success is True
    assert result.parameters is not None
    assert result.parameters.component_type == ComponentType.CYLINDER
    assert result.parameters.status == ExtractionStatus.COMPLETE


def test_parse_extraction_output_empty():
    result = parse_extraction_output("", "test input")
    assert result.success is False
    assert result.error is not None
    assert result.error.error_type == "empty_response"


def test_parse_extraction_output_invalid_json():
    result = parse_extraction_output("not json at all", "test input")
    assert result.success is False
    assert result.error.error_type == "invalid_json"


def test_parse_extraction_output_unsupported_component():
    raw = '{"component_type": "spaceship", "status": "unsupported", "unit": "mm", "parameters": {}, "features": [], "missing_parameters": [], "ambiguities": [], "assumptions": []}'
    result = parse_extraction_output(raw, "Build a spaceship")
    assert result.success is True
    assert result.parameters.component_type == ComponentType.UNSUPPORTED
    assert result.parameters.status == ExtractionStatus.UNSUPPORTED


# ------------------------------------------------------------------
# Engineering checks tests
# ------------------------------------------------------------------
def test_validate_positive_dimensions():
    params = {
        "length": ParameterValue(value=100.0, unit=Unit.MM),
        "width": ParameterValue(value=-5.0, unit=Unit.MM),
    }
    results = validate_positive_dimensions(params, ["length", "width", "height"])
    assert len(results) == 2  # only present parameters are checked
    assert results[0].passed is True  # length
    assert results[1].passed is False  # width negative


def test_validate_hollow_cylinder_valid():
    params = {
        "outer_diameter": ParameterValue(value=50.0, unit=Unit.MM),
        "inner_diameter": ParameterValue(value=30.0, unit=Unit.MM),
        "height": ParameterValue(value=100.0, unit=Unit.MM),
    }
    results = validate_hollow_cylinder(params)
    assert all(r.passed for r in results)


def test_validate_hollow_cylinder_invalid_inner_larger():
    params = {
        "outer_diameter": ParameterValue(value=30.0, unit=Unit.MM),
        "inner_diameter": ParameterValue(value=50.0, unit=Unit.MM),
        "height": ParameterValue(value=100.0, unit=Unit.MM),
    }
    results = validate_hollow_cylinder(params)
    failed = [r for r in results if not r.passed]
    assert len(failed) >= 1
    assert any("inner_diameter" in r.message for r in failed)


def test_validate_plate_with_holes():
    params = {
        "length": ParameterValue(value=100.0, unit=Unit.MM),
        "width": ParameterValue(value=60.0, unit=Unit.MM),
        "thickness": ParameterValue(value=6.0, unit=Unit.MM),
        "hole_diameter": ParameterValue(value=8.0, unit=Unit.MM),
    }
    results = validate_plate_with_holes(params)
    assert all(r.passed for r in results)


def test_validate_component_parameters_missing():
    params = {"diameter": ParameterValue(value=40.0, unit=Unit.MM)}
    report = validate_component_parameters(ComponentType.CYLINDER, params, ["diameter", "height"])
    assert report.passed is False
    assert any("height" in e for e in report.errors)


def test_validate_extraction_complete():
    ep = ExtractedParameters(
        component_type=ComponentType.CYLINDER,
        status=ExtractionStatus.COMPLETE,
        parameters={
            "diameter": ParameterValue(value=40.0, unit=Unit.MM),
            "height": ParameterValue(value=80.0, unit=Unit.MM),
        },
    )
    report = validate_extraction(ep, ["diameter", "height"])
    assert report.passed is True


# ------------------------------------------------------------------
# Context handler tests
# ------------------------------------------------------------------
def test_context_handler_merge_first_query():
    handler = ContextHandler()
    ep = ExtractedParameters(
        component_type=ComponentType.CYLINDER,
        status=ExtractionStatus.COMPLETE,
        parameters={"diameter": ParameterValue(value=40.0, unit=Unit.MM), "height": ParameterValue(value=80.0, unit=Unit.MM)},
    )
    result = handler.merge_with_context("session1", ep)
    assert result.component_type == ComponentType.CYLINDER
    assert result.status == ExtractionStatus.COMPLETE


def test_context_handler_merge_follow_up():
    handler = ContextHandler()
    # First query
    ep1 = ExtractedParameters(
        component_type=ComponentType.CYLINDER,
        status=ExtractionStatus.COMPLETE,
        parameters={"diameter": ParameterValue(value=40.0, unit=Unit.MM), "height": ParameterValue(value=80.0, unit=Unit.MM)},
    )
    handler.merge_with_context("session1", ep1)

    # Follow-up: change height
    ep2 = ExtractedParameters(
        component_type=ComponentType.CYLINDER,
        status=ExtractionStatus.COMPLETE,
        parameters={"height": ParameterValue(value=100.0, unit=Unit.MM)},
    )
    result = handler.merge_with_context("session1", ep2)
    assert result.parameters["diameter"].value == 40.0  # preserved
    assert result.parameters["height"].value == 100.0  # updated


def test_context_isolation():
    handler = ContextHandler()
    ep = ExtractedParameters(
        component_type=ComponentType.BOX,
        status=ExtractionStatus.COMPLETE,
        parameters={"length": ParameterValue(value=10.0, unit=Unit.MM)},
    )
    handler.merge_with_context("session_a", ep)
    assert handler.get("session_b") is None


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

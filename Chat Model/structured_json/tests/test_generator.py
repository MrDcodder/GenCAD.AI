"""Unit tests for the structured JSON generation module."""

from __future__ import annotations

import pytest

from structured_json.schemas import (
    StandardComponentJSON,
    StructuredParameter,
    StructuredFeature,
    AmbiguityDetail,
    GenerationStatus,
    JSONSchemaVersion,
    GeneratorConfig,
    StructuredJSONResult,
    StructuredJSONError,
)
from structured_json.component_registry import (
    get_component_definition,
    get_required_parameters,
    is_supported_component,
    resolve_component_type,
    list_supported_components,
    COMPONENT_REGISTRY,
)
from structured_json.parameter_mapper import (
    normalise_parameter_name,
    normalise_parameters,
    is_known_parameter,
)
from structured_json.unit_normalizer import (
    to_standard_length,
    normalize_unit,
    format_unit_for_json,
    STANDARD_LENGTH_UNIT,
    STANDARD_ANGLE_UNIT,
)
from structured_json.feature_mapper import (
    map_feature,
    map_features,
    normalise_feature_type,
    deduplicate_features,
)
from structured_json.modification_handler import (
    apply_modification,
    detect_component_reference,
)
from structured_json.error_handler import (
    make_error,
    unknown_component_error,
    unknown_parameter_error,
    missing_required_field_error,
    invalid_value_error,
    unknown_unit_error,
    conflicting_mapping_error,
    validation_error,
    serialisation_error,
    unsupported_schema_version_error,
)
from structured_json.generator import (
    JSONGenerator,
    generate_standard_json,
    serialise_to_json,
    parse_standard_json,
)
from structured_json.serializer import (
    serialise_to_dict,
    parse_result_to_json,
    result_to_dict,
)

from parameter_extraction.schemas import (
    ExtractedParameters as ExtractedParams,
    ComponentType as PEComponentType,
    ExtractionStatus as PEEStatus,
    ParameterValue as PEParameterValue,
    GeometricFeature as PEGeometricFeature,
    Unit as PEUnit,
)
from parameter_extraction.component_registry import (
    resolve_component_type as pe_resolve_component_type,
)


# ------------------------------------------------------------------
# Schema tests
# ------------------------------------------------------------------
def test_standard_component_json_creation():
    json_obj = StandardComponentJSON(
        component_id="component_001",
        component_type="hollow_cylinder",
        status=GenerationStatus.SUCCESS,
        parameters={
            "outer_diameter": StructuredParameter(value=50.0, unit="mm"),
            "inner_diameter": StructuredParameter(value=30.0, unit="mm"),
            "height": StructuredParameter(value=100.0, unit="mm"),
        },
    )
    assert json_obj.component_id == "component_001"
    assert json_obj.component_type == "hollow_cylinder"
    assert json_obj.status == GenerationStatus.SUCCESS
    assert json_obj.schema_version == JSONSchemaVersion.V1_0


def test_standard_component_json_empty_component_id_fails():
    with pytest.raises(Exception):
        StandardComponentJSON(
            component_id="",
            component_type="cylinder",
            status=GenerationStatus.SUCCESS,
        )


# ------------------------------------------------------------------
# Component registry tests
# ------------------------------------------------------------------
def test_get_required_parameters_hollow_cylinder():
    req = get_required_parameters("hollow_cylinder")
    assert "outer_diameter" in req
    assert "inner_diameter" in req
    assert "height" in req


def test_is_supported_component():
    assert is_supported_component("cylinder") is True
    assert is_supported_component("box") is True
    assert is_supported_component("spaceship") is False


def test_resolve_component_type_aliases():
    assert resolve_component_type("tube") == "hollow_cylinder"
    assert resolve_component_type("sleeve") == "hollow_cylinder"
    assert resolve_component_type("spacer") == "hollow_cylinder"
    assert resolve_component_type("bush") == "hollow_cylinder"
    assert resolve_component_type("plate") == "rectangular_plate"
    assert resolve_component_type("l-bracket") == "simple_mounting_bracket"
    assert resolve_component_type("unknown_thing") is None


def test_list_supported_components():
    comps = list_supported_components()
    assert "cylinder" in comps
    assert "box" in comps
    assert len(comps) >= 15


# ------------------------------------------------------------------
# Parameter mapper tests
# ------------------------------------------------------------------
def test_normalise_parameter_name():
    assert normalise_parameter_name("OD") == "outer_diameter"
    assert normalise_parameter_name("Outside diameter") == "outer_diameter"
    assert normalise_parameter_name("ID") == "inner_diameter"
    assert normalise_parameter_name("Inside diameter") == "inner_diameter"
    assert normalise_parameter_name("wall thickness") == "thickness"
    assert normalise_parameter_name("hole dia") == "hole_diameter"
    assert normalise_parameter_name("unknown_param") is None


def test_normalise_parameters():
    raw = {"OD": 50.0, "ID": 30.0, "Height": 100.0}
    norm = normalise_parameters(raw)
    assert "outer_diameter" in norm
    assert "inner_diameter" in norm
    assert "height" in norm


def test_is_known_parameter():
    assert is_known_parameter("OD") is True
    assert is_known_parameter("outer_diameter") is True
    assert is_known_parameter("unknown_param") is False


# ------------------------------------------------------------------
# Unit normalizer tests
# ------------------------------------------------------------------
def test_to_standard_length_conversions():
    assert to_standard_length(50, "mm") == 50.0
    assert to_standard_length(5, "cm") == 50.0
    assert to_standard_length(0.1, "m") == 100.0
    assert to_standard_length(2, "inch") == 50.8


def test_normalize_unit():
    assert normalize_unit("mm") == "mm"
    assert normalize_unit("CM") == "cm"
    assert normalize_unit("inch") == "inch"
    assert normalize_unit("unknown") is None


def test_format_unit_for_json():
    assert format_unit_for_json(None) == "mm"
    assert format_unit_for_json("cm") == "cm"
    assert format_unit_for_json("inch") == "inch"


# ------------------------------------------------------------------
# Feature mapper tests
# ------------------------------------------------------------------
def test_normalise_feature_type():
    assert normalise_feature_type("hole") == "hole"
    assert normalise_feature_type("Holes") == "hole"
    assert normalise_feature_type("mounting hole") == "hole"


def test_map_feature():
    raw = {
        "feature_type": "hole",
        "parameters": {"diameter": {"value": 8.0, "unit": "mm"}},
        "count": 4,
    }
    feature = map_feature(raw)
    assert feature is not None
    assert feature.feature_type == "hole"
    assert feature.count == 4
    assert feature.parameters["diameter"].value == 8.0


def test_map_features():
    raw_features = [
        {"feature_type": "hole", "parameters": {"diameter": {"value": 5.0, "unit": "mm"}}, "count": 2},
        {"feature_type": "fillet", "parameters": {"radius": {"value": 2.0, "unit": "mm"}}},
    ]
    features = map_features(raw_features)
    assert len(features) == 2


def test_deduplicate_features():
    f1 = StructuredFeature(feature_type="hole", parameters={"diameter": StructuredParameter(value=5.0, unit="mm")}, count=2)
    f2 = StructuredFeature(feature_type="hole", parameters={"diameter": StructuredParameter(value=8.0, unit="mm")}, count=4)
    f3 = StructuredFeature(feature_type="fillet", parameters={"radius": StructuredParameter(value=2.0, unit="mm")})
    result = deduplicate_features([f1, f2, f3])
    assert len(result) == 2  # hole appears once, fillet once


# ------------------------------------------------------------------
# Modification handler tests
# ------------------------------------------------------------------
def test_apply_modification_preserves_unchanged():
    existing = StandardComponentJSON(
        component_id="component_001",
        component_type="cylinder",
        status=GenerationStatus.SUCCESS,
        parameters={
            "diameter": StructuredParameter(value=40.0, unit="mm"),
            "height": StructuredParameter(value=80.0, unit="mm"),
        },
    )
    modified = apply_modification(
        existing_json=existing,
        updated_parameters={"height": 100.0},
    )
    assert modified.parameters["diameter"].value == 40.0  # preserved
    assert modified.parameters["height"].value == 100.0  # updated
    assert modified.modification_metadata is not None
    assert len(modified.modification_metadata) == 1


def test_detect_component_reference():
    assert detect_component_reference("Change its height to 100") is True
    assert detect_component_reference("Modify that component") is True
    assert detect_component_reference("Create a new plate") is False


# ------------------------------------------------------------------
# Error handler tests
# ------------------------------------------------------------------
def test_make_error():
    err = make_error("test_error", "Test message", recoverable=True)
    assert err.error_type == "test_error"
    assert err.message == "Test message"
    assert err.recoverable is True


def test_unknown_component_error():
    err = unknown_component_error("spaceship")
    assert err.error_type == "unknown_component"
    assert "spaceship" in err.message


def test_conflicting_mapping_error():
    err = conflicting_mapping_error("diameter", 40.0, 60.0)
    assert err.error_type == "conflicting_mapping"
    assert err.recoverable is False


# ------------------------------------------------------------------
# Generator tests
# ------------------------------------------------------------------
def test_generator_hollow_cylinder_complete():
    gen = JSONGenerator()
    extracted = ExtractedParams(
        component_type=PEComponentType.HOLLOW_CYLINDER,
        status=PEEStatus.COMPLETE,
        parameters={
            "outer_diameter": PEParameterValue(value=50.0, unit=PEUnit.MM),
            "inner_diameter": PEParameterValue(value=30.0, unit=PEUnit.MM),
            "height": PEParameterValue(value=100.0, unit=PEUnit.MM),
        },
        features=[],
        missing_parameters=[],
        ambiguities=[],
        assumptions=[],
        raw_input="Create a hollow cylinder OD 50 ID 30 height 100",
    )
    result = gen.generate(extracted, session_id="test1")
    assert result.success is True
    assert result.json is not None
    assert result.json.component_type == "hollow_cylinder"
    assert result.json.status == GenerationStatus.SUCCESS
    assert result.json.parameters["outer_diameter"].value == 50.0
    assert result.json.parameters["inner_diameter"].value == 30.0
    assert result.json.parameters["height"].value == 100.0


def test_generator_incomplete_missing_params():
    gen = JSONGenerator()
    extracted = ExtractedParams(
        component_type=PEComponentType.HOLLOW_CYLINDER,
        status=PEEStatus.INCOMPLETE,
        parameters={
            "outer_diameter": PEParameterValue(value=50.0, unit=PEUnit.MM),
        },
        features=[],
        missing_parameters=["inner_diameter", "height"],
        ambiguities=[],
        assumptions=[],
        raw_input="Create a hollow cylinder OD 50",
    )
    result = gen.generate(extracted, session_id="test2")
    assert result.success is True
    assert result.json is not None
    assert result.json.status == GenerationStatus.INCOMPLETE
    assert "inner_diameter" in result.json.missing_parameters
    assert "height" in result.json.missing_parameters


def test_generator_unsupported_component():
    gen = JSONGenerator()
    extracted = ExtractedParams(
        component_type=PEComponentType.UNSUPPORTED,
        status=PEEStatus.UNSUPPORTED,
        parameters={},
        features=[],
        missing_parameters=[],
        ambiguities=["FEA is not supported"],
        assumptions=[],
        raw_input="Run finite element analysis",
    )
    result = gen.generate(extracted, session_id="test3")
    assert result.success is True
    assert result.json is not None
    assert result.json.component_type == "unsupported"
    assert result.json.status == GenerationStatus.UNSUPPORTED


def test_generator_unit_conversion():
    gen = JSONGenerator()
    extracted = ExtractedParams(
        component_type=PEComponentType.CYLINDER,
        status=PEEStatus.COMPLETE,
        parameters={
            "diameter": PEParameterValue(value=5.0, unit=PEUnit.CM, original_value=5.0, original_unit=PEUnit.CM),
            "height": PEParameterValue(value=2.0, unit=PEUnit.INCH, original_value=2.0, original_unit=PEUnit.INCH),
        },
        features=[],
        missing_parameters=[],
        ambiguities=[],
        assumptions=[],
        raw_input="Create a cylinder 5cm diameter 2 inch height",
    )
    result = gen.generate(extracted, session_id="test4")
    assert result.success is True
    assert result.json.parameters["diameter"].value == 50.0  # 5 cm -> 50 mm
    assert result.json.parameters["height"].value == 50.8  # 2 inch -> 50.8 mm


def test_generator_modification():
    gen = JSONGenerator()
    existing = StandardComponentJSON(
        component_id="component_001",
        component_type="cylinder",
        status=GenerationStatus.SUCCESS,
        parameters={
            "diameter": StructuredParameter(value=40.0, unit="mm"),
            "height": StructuredParameter(value=80.0, unit="mm"),
        },
    )
    mod_request = {
        "operation": "modify",
        "updated_parameters": {"height": 100.0},
    }
    result = gen.generate(
        ExtractedParams(
            component_type=PEComponentType.CYLINDER,
            status=PEEStatus.COMPLETE,
            parameters={},
            features=[],
            missing_parameters=[],
            ambiguities=[],
            assumptions=[],
            raw_input="Change its height to 100",
        ),
        session_id="test5",
        existing_json=existing,
        modification_request=mod_request,
    )
    assert result.success is True
    assert result.json.parameters["diameter"].value == 40.0  # preserved
    assert result.json.parameters["height"].value == 100.0  # updated


def test_convenience_generate_standard_json():
    result = generate_standard_json(
        ExtractedParams(
            component_type=PEComponentType.BOX,
            status=PEEStatus.COMPLETE,
            parameters={
                "length": PEParameterValue(value=100.0, unit=PEUnit.MM),
                "width": PEParameterValue(value=80.0, unit=PEUnit.MM),
                "height": PEParameterValue(value=10.0, unit=PEUnit.MM),
            },
            features=[],
            missing_parameters=[],
            ambiguities=[],
            assumptions=[],
            raw_input="Create a box 100x80x10",
        ),
        session_id="test6",
    )
    assert result.success is True
    assert result.json.component_type == "box"


def test_serialise_and_parse():
    json_obj = StandardComponentJSON(
        component_id="component_001",
        component_type="cylinder",
        status=GenerationStatus.SUCCESS,
        parameters={"diameter": StructuredParameter(value=40.0, unit="mm")},
    )
    json_str = serialise_to_json(json_obj)
    assert '"cylinder"' in json_str
    assert '"diameter"' in json_str

    parsed = parse_standard_json(json_str)
    assert parsed.component_type == "cylinder"
    assert parsed.parameters["diameter"].value == 40.0


def test_result_to_dict():
    result = StructuredJSONResult(
        success=True,
        json=StandardComponentJSON(
            component_id="component_001",
            component_type="cylinder",
            status=GenerationStatus.SUCCESS,
        ),
        raw_input="test",
    )
    d = result_to_dict(result)
    assert d["success"] is True
    assert d["raw_input"] == "test"
    assert "json" in d


def test_generator_stats():
    gen = JSONGenerator()
    stats = gen.get_stats()
    assert "total_calls" in stats
    assert "success_count" in stats
    assert "error_count" in stats


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

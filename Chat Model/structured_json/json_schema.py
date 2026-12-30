"""
Versioned JSON Schema for the standardised engineering JSON representation.

This module defines the JSON Schema (draft-07) that the StandardComponentJSON
Pydantic model must conform to. The schema is versioned and can be used for
external validation, documentation, and downstream consumers.

Schema version: 1.0
"""

from __future__ import annotations

from typing import Dict, Any


# ---------------------------------------------------------------------------
# JSON Schema (draft-07) for StandardComponentJSON
# ---------------------------------------------------------------------------

STANDARD_COMPONENT_JSON_SCHEMA: Dict[str, Any] = {
    "$schema": "http://json-schema.org/draft-07/schema#",
    "$id": "https://gencad.ai/schemas/standard_component_json/1.0",
    "title": "StandardComponentJSON",
    "description": "Standardised engineering JSON representation for parametric CAD components.",
    "type": "object",
    "required": [
        "schema_version",
        "component_id",
        "component_type",
        "status",
        "units",
        "parameters",
        "features",
        "missing_parameters",
        "ambiguities",
        "assumptions",
        "metadata",
    ],
    "properties": {
        "schema_version": {
            "type": "string",
            "enum": ["1.0"],
            "description": "Version of the JSON schema.",
        },
        "component_id": {
            "type": "string",
            "description": "Unique identifier for the component.",
            "minLength": 1,
        },
        "component_type": {
            "type": "string",
            "description": "Canonical component type name.",
            "enum": [
                "box", "cylinder", "hollow_cylinder", "cone", "sphere",
                "rectangular_plate", "shaft", "disc", "prism",
                "plate_with_holes", "cylinder_with_holes", "shaft_with_steps",
                "block_with_pockets", "mounting_plate", "simple_mounting_bracket",
                "unsupported",
            ],
        },
        "status": {
            "type": "string",
            "enum": ["success", "incomplete", "unsupported", "ambiguous", "conflict", "error"],
            "description": "Generation status.",
        },
        "units": {
            "type": "object",
            "properties": {
                "length": {"type": "string", "enum": ["mm", "cm", "m", "inch"]},
                "angle": {"type": "string", "enum": ["degree", "radian"]},
            },
            "required": ["length", "angle"],
            "additionalProperties": False,
        },
        "parameters": {
            "type": "object",
            "description": "Standardised component parameters.",
            "additionalProperties": {
                "type": "object",
                "required": ["value", "unit"],
                "properties": {
                    "value": {"type": "number"},
                    "unit": {"type": "string"},
                    "original_value": {"type": "number"},
                    "original_unit": {"type": "string"},
                    "source_span": {"type": "string"},
                },
            },
        },
        "features": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["feature_type"],
                "properties": {
                    "feature_type": {"type": "string"},
                    "parameters": {
                        "type": "object",
                        "additionalProperties": {
                            "type": "object",
                            "required": ["value", "unit"],
                            "properties": {
                                "value": {"type": "number"},
                                "unit": {"type": "string"},
                                "original_value": {"type": "number"},
                                "original_unit": {"type": "string"},
                                "source_span": {"type": "string"},
                            },
                        },
                    },
                    "count": {"type": "integer", "minimum": 1},
                    "positions": {
                        "type": "array",
                        "items": {
                            "type": "array",
                            "items": {"type": "number"},
                            "minItems": 3,
                            "maxItems": 3,
                        },
                    },
                    "orientation": {"type": "string"},
                    "description": {"type": "string"},
                },
            },
        },
        "missing_parameters": {
            "type": "array",
            "items": {"type": "string"},
        },
        "ambiguities": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["issue"],
                "properties": {
                    "parameter": {"type": "string"},
                    "issue": {"type": "string"},
                    "provided_values": {"type": "object"},
                    "suggested_resolution": {"type": "string"},
                },
            },
        },
        "assumptions": {
            "type": "array",
            "items": {"type": "string"},
        },
        "modification_metadata": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["field", "new_value", "timestamp"],
                "properties": {
                    "field": {"type": "string"},
                    "old_value": {},
                    "new_value": {},
                    "timestamp": {"type": "string", "format": "date-time"},
                },
            },
        },
        "metadata": {
            "type": "object",
            "properties": {
                "source": {"type": "string"},
                "model": {"type": "string"},
                "timestamp": {"type": "string", "format": "date-time"},
            },
        },
    },
    "additionalProperties": False,
}


# ---------------------------------------------------------------------------
# Component-specific required parameter schemas
# ---------------------------------------------------------------------------

COMPONENT_PARAMETER_SCHEMAS: Dict[str, Dict[str, Any]] = {
    "box": {
        "required": ["length", "width", "height"],
        "optional": ["material", "tolerance"],
    },
    "cylinder": {
        "required": ["diameter", "height"],
        "optional": ["material", "tolerance"],
    },
    "hollow_cylinder": {
        "required": ["outer_diameter", "inner_diameter", "height"],
        "optional": ["material", "tolerance"],
    },
    "cone": {
        "required": ["base_diameter", "height"],
        "optional": ["top_diameter", "material", "tolerance"],
    },
    "sphere": {
        "required": ["diameter"],
        "optional": ["material", "tolerance"],
    },
    "rectangular_plate": {
        "required": ["length", "width", "thickness"],
        "optional": ["material", "tolerance"],
    },
    "shaft": {
        "required": ["diameter", "length"],
        "optional": ["material", "tolerance"],
    },
    "disc": {
        "required": ["diameter", "thickness"],
        "optional": ["material", "tolerance"],
    },
    "prism": {
        "required": ["base_type", "base_dimension", "height"],
        "optional": ["material", "tolerance"],
    },
    "plate_with_holes": {
        "required": ["length", "width", "thickness", "hole_count", "hole_diameter"],
        "optional": ["hole_positions", "material", "tolerance"],
    },
    "cylinder_with_holes": {
        "required": ["diameter", "height", "hole_count", "hole_diameter"],
        "optional": ["hole_positions", "material", "tolerance"],
    },
    "shaft_with_steps": {
        "required": ["sections"],
        "optional": ["material", "tolerance"],
    },
    "block_with_pockets": {
        "required": ["length", "width", "thickness", "pocket_count"],
        "optional": ["pocket_dimensions", "pocket_positions", "material", "tolerance"],
    },
    "mounting_plate": {
        "required": ["length", "width", "thickness", "hole_count", "hole_diameter"],
        "optional": ["hole_positions", "material", "tolerance"],
    },
    "simple_mounting_bracket": {
        "required": ["length", "width", "thickness", "leg_width", "hole_count", "hole_diameter"],
        "optional": ["hole_positions", "material", "tolerance"],
    },
}


def get_json_schema() -> Dict[str, Any]:
    """Return the current JSON schema dict."""
    return STANDARD_COMPONENT_JSON_SCHEMA


def get_component_parameter_schema(component_type: str) -> Optional[Dict[str, Any]]:
    """Return the required/optional parameter schema for a component type."""
    return COMPONENT_PARAMETER_SCHEMAS.get(component_type)


def get_required_parameters_for_component(component_type: str) -> list[str]:
    """Return the list of required parameter names for a component type."""
    schema = COMPONENT_PARAMETER_SCHEMAS.get(component_type)
    if schema is None:
        return []
    return list(schema.get("required", []))


def get_optional_parameters_for_component(component_type: str) -> list[str]:
    """Return the list of optional parameter names for a component type."""
    schema = COMPONENT_PARAMETER_SCHEMAS.get(component_type)
    if schema is None:
        return []
    return list(schema.get("optional", []))

"""
Serializer module for the structured JSON generator.

Provides JSON serialisation/deserialisation utilities for
StandardComponentJSON objects.
"""

from __future__ import annotations

import json
from typing import Any, Dict, Optional

from .schemas import StandardComponentJSON, StructuredJSONResult


def serialise_to_json(
    standard_json: StandardComponentJSON,
    indent: int = 2,
) -> str:
    """Serialise a StandardComponentJSON to a JSON string."""
    return standard_json.model_dump_json(indent=indent)


def serialise_to_dict(
    standard_json: StandardComponentJSON,
) -> Dict[str, Any]:
    """Serialise a StandardComponentJSON to a Python dict."""
    return standard_json.model_dump()


def parse_standard_json(
    json_str: str,
) -> StandardComponentJSON:
    """Parse a JSON string into a StandardComponentJSON."""
    return StandardComponentJSON.model_validate_json(json_str)


def parse_result_to_json(
    result: StructuredJSONResult,
    indent: int = 2,
) -> Optional[str]:
    """Serialise a successful StructuredJSONResult to JSON string."""
    if not result.success or result.json is None:
        return None
    return result.json.model_dump_json(indent=indent)


def result_to_dict(
    result: StructuredJSONResult,
) -> Dict[str, Any]:
    """Convert a StructuredJSONResult to a dict for API responses."""
    output: Dict[str, Any] = {
        "success": result.success,
        "raw_input": result.raw_input,
    }
    if result.success and result.json is not None:
        output["json"] = result.json.model_dump()
    if result.error is not None:
        output["error"] = result.error.model_dump()
    return output

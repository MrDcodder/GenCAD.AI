"""
Response parser for the parameter extraction module.

Parses the LLM's JSON output, strips markdown fences, extracts the first valid
JSON object, and handles malformed responses with safe fallback behaviour.
"""

from __future__ import annotations

import json
import re
import logging
from typing import Any, Dict, List, Optional

from .schemas import (
    ExtractionResult,
    ExtractionError,
    ExtractedParameters,
    ComponentType,
    ExtractionStatus,
    ParameterValue,
    GeometricFeature,
    FeatureType,
    Unit,
)

logger = logging.getLogger("parameter_extraction.response_parser")


def strip_markdown(text: str) -> str:
    """Remove markdown code block fences from text."""
    text = re.sub(r"```json\s*", "", text)
    text = re.sub(r"```\s*", "", text)
    return text.strip()


def extract_json_object(text: str) -> Optional[Dict[str, Any]]:
    """Extract the first valid JSON object from text.

    Returns the parsed dict or None if no valid JSON object is found.
    """
    text = strip_markdown(text)

    start = text.find("{")
    if start < 0:
        return None

    # Track brace depth to find the matching closing brace
    depth = 0
    in_string = False
    escape = False
    for i in range(start, len(text)):
        ch = text[i]
        if escape:
            escape = False
            continue
        if ch == "\\":
            escape = True
            continue
        if in_string:
            if ch == '"':
                in_string = False
            continue
        if ch == '"':
            in_string = True
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                json_str = text[start : i + 1]
                try:
                    return json.loads(json_str)
                except json.JSONDecodeError:
                    return None
    return None


def parse_extraction_output(
    raw_text: str,
    user_input: str,
    model_name: Optional[str] = None,
) -> ExtractionResult:
    """Parse the LLM's raw extraction output into an ExtractionResult.

    Handles empty responses, invalid JSON, missing fields, and malformed output
    with safe fallback behaviour.
    """
    # Empty response
    if not raw_text or not raw_text.strip():
        return _error_result(
            error_type="empty_response",
            message="LLM returned an empty response.",
            user_input=user_input,
            recoverable=True,
        )

    # Extract JSON object
    parsed = extract_json_object(raw_text)
    if parsed is None:
        return _error_result(
            error_type="invalid_json",
            message="LLM output did not contain a valid JSON object.",
            user_input=user_input,
            details={"raw_output": raw_text[:500]},
            recoverable=True,
        )

    # Validate required top-level fields
    required_fields = ["component_type", "status", "unit", "parameters",
                       "features", "missing_parameters", "ambiguities", "assumptions"]
    missing_fields = [f for f in required_fields if f not in parsed]
    if missing_fields:
        return _error_result(
            error_type="missing_fields",
            message=f"LLM output missing required fields: {', '.join(missing_fields)}.",
            user_input=user_input,
            details={"parsed": parsed, "missing_fields": missing_fields},
            recoverable=True,
        )

    # Validate component_type
    component_type_str = str(parsed.get("component_type", ""))
    try:
        component_type = ComponentType(component_type_str)
    except ValueError:
        # Unknown component type -> mark as unsupported
        component_type = ComponentType.UNSUPPORTED
        status = ExtractionStatus.UNSUPPORTED
        # Build a minimal unsupported result
        return ExtractionResult(
            success=True,
            parameters=ExtractedParameters(
                component_type=component_type,
                status=status,
                unit=Unit.MM,
                parameters={},
                features=[],
                missing_parameters=[],
                ambiguities=[f"Unknown or unsupported component type: {component_type_str}"],
                assumptions=[],
                confidence=0.0,
                raw_input=user_input,
                model_name=model_name,
            ),
            error=None,
        )

    # Validate status
    status_str = str(parsed.get("status", ""))
    try:
        status = ExtractionStatus(status_str)
    except ValueError:
        status = ExtractionStatus.ERROR

    # Build ExtractedParameters
    try:
        ext_params = _build_extracted_parameters(
            parsed=parsed,
            component_type=component_type,
            status=status,
            user_input=user_input,
            model_name=model_name,
        )
    except Exception as exc:
        logger.warning("Failed to build extracted parameters: %s", exc)
        return _error_result(
            error_type="parse_error",
            message=f"Failed to parse extraction output: {exc}",
            user_input=user_input,
            details={"parsed": parsed},
            recoverable=True,
        )

    return ExtractionResult(
        success=True,
        parameters=ext_params,
        error=None,
    )


def _build_extracted_parameters(
    parsed: Dict[str, Any],
    component_type: ComponentType,
    status: ExtractionStatus,
    user_input: str,
    model_name: Optional[str] = None,
) -> ExtractedParameters:
    """Build an ExtractedParameters object from parsed JSON."""

    # Parameters
    raw_params = parsed.get("parameters", {}) or {}
    parameters: Dict[str, ParameterValue] = {}
    for key, val in raw_params.items():
        if isinstance(val, dict):
            parameters[str(key)] = ParameterValue(
                value=val.get("value", 0.0),
                unit=Unit(str(val.get("unit", "mm"))) if val.get("unit") else Unit.MM,
                original_value=val.get("original_value"),
                original_unit=Unit(str(val.get("original_unit"))) if val.get("original_unit") else None,
                source_span=val.get("source_span"),
            )
        elif isinstance(val, (int, float)):
            parameters[str(key)] = ParameterValue(
                value=float(val),
                unit=Unit.MM,
            )

    # Features
    features: List[GeometricFeature] = []
    for f in parsed.get("features", []) or []:
        feat_params: Dict[str, ParameterValue] = {}
        for k, v in (f.get("parameters") or {}).items():
            if isinstance(v, dict):
                feat_params[str(k)] = ParameterValue(
                    value=v.get("value", 0.0),
                    unit=Unit(str(v.get("unit", "mm"))) if v.get("unit") else Unit.MM,
                )
            elif isinstance(v, (int, float)):
                feat_params[str(k)] = ParameterValue(value=float(v), unit=Unit.MM)
        ft_str = str(f.get("feature_type", "hole")) if f.get("feature_type") else "hole"
        try:
            feature_type = FeatureType(ft_str)
        except ValueError:
            feature_type = FeatureType.HOLE
        features.append(
            GeometricFeature(
                feature_type=feature_type,
                parameters=feat_params,
                count=f.get("count"),
                positions=f.get("positions"),
                description=f.get("description"),
            )
        )

    return ExtractedParameters(
        component_type=component_type,
        status=status,
        unit=Unit(str(parsed.get("unit", "mm"))) if parsed.get("unit") else Unit.MM,
        parameters=parameters,
        features=features,
        missing_parameters=list(parsed.get("missing_parameters", []) or []),
        ambiguities=list(parsed.get("ambiguities", []) or []),
        assumptions=list(parsed.get("assumptions", []) or []),
        confidence=float(parsed.get("confidence", 0.0) or 0.0),
        raw_input=user_input,
        model_version=model_name,
    )


def _error_result(
    error_type: str,
    message: str,
    user_input: str,
    details: Optional[Dict[str, Any]] = None,
    recoverable: bool = True,
) -> ExtractionResult:
    """Build an ExtractionResult with an error."""
    return ExtractionResult(
        success=False,
        parameters=None,
        error=ExtractionError(
            error_type=error_type,
            message=message,
            recoverable=recoverable,
            details=details or {},
        ),
        raw_input=user_input,
    )

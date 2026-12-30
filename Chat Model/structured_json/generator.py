"""
Main JSON generator module.

Orchestrates the full JSON generation pipeline:

Extracted Parameters
  ↓
Component Registry Lookup
  ↓
Parameter Name Normalisation
  ↓
Unit Normalisation
  ↓
Feature Structuring
  ↓
Missing Parameter Mapping
  ↓
Ambiguity Mapping
  ↓
JSON Object Construction
  ↓
Pydantic Validation
  ↓
Serialised JSON Output

Pure deterministic Python — no LLM calls.
"""

from __future__ import annotations

import hashlib
import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Optional, Any, Dict, List

from parameter_extraction.schemas import (
    ExtractedParameters as ExtractedParams,
    ComponentType as PEComponentType,
    ExtractionStatus as PEEStatus,
    ParameterValue as PEParameterValue,
    GeometricFeature as PEGeometricFeature,
)
from parameter_extraction.component_registry import (
    resolve_component_type as pe_resolve_component_type,
    is_supported_component as pe_is_supported_component,
    get_required_parameters as pe_get_required_parameters,
)

from .schemas import (
    StandardComponentJSON,
    StructuredJSONResult,
    StructuredJSONError,
    StructuredParameter,
    StructuredFeature,
    AmbiguityDetail,
    GenerationStatus,
    JSONSchemaVersion,
    GeneratorConfig,
)
from .component_registry import (
    get_component_definition,
    get_required_parameters,
    is_supported_component,
    resolve_component_type,
    list_supported_components,
)
from .parameter_mapper import normalise_parameters, normalise_parameter_name
from .unit_normalizer import (
    to_standard_length,
    format_unit_for_json,
    STANDARD_LENGTH_UNIT,
    STANDARD_ANGLE_UNIT,
)
from .feature_mapper import map_features, deduplicate_features
from .modification_handler import apply_modification, detect_component_reference
from .error_handler import (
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

logger = logging.getLogger("structured_json.generator")


class JSONGenerator:
    """Deterministic structured JSON generator."""

    def __init__(
        self,
        config: Optional[GeneratorConfig] = None,
    ):
        self.config = config or GeneratorConfig()
        self._calls = 0
        self._success_count = 0
        self._error_count = 0

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def generate(
        self,
        extracted_parameters: ExtractedParams,
        session_id: str = "default",
        existing_json: Optional[StandardComponentJSON] = None,
        modification_request: Optional[Dict[str, Any]] = None,
    ) -> StructuredJSONResult:
        """Generate a standardised JSON representation from extracted parameters.

        Args:
            extracted_parameters: Output from the parameter extraction module.
            session_id: Conversation session identifier.
            existing_json: Existing JSON to modify (for follow-up queries).
            modification_request: Modification instructions (operation, updated_parameters, etc.).

        Returns:
            StructuredJSONResult with the standardised JSON or error info.
        """
        self._calls += 1
        start = datetime.now(timezone.utc)

        try:
            result = self._generate_internal(
                extracted_parameters,
                session_id,
                existing_json,
                modification_request,
            )
            if result.success:
                self._success_count += 1
            else:
                self._error_count += 1
            return result
        except Exception as exc:
            self._error_count += 1
            logger.exception("JSON generation failed unexpectedly: %s", exc)
            return StructuredJSONResult(
                success=False,
                json=None,
                error=make_error(
                    error_type="validation_error",
                    message=f"Unexpected generation error: {exc}",
                    recoverable=True,
                    details={"exception": str(exc)},
                ),
                raw_input=extracted_parameters.raw_input,
            )

    # ------------------------------------------------------------------
    # Internal generation pipeline
    # ------------------------------------------------------------------
    def _generate_internal(
        self,
        extracted: ExtractedParams,
        session_id: str,
        existing_json: Optional[StandardComponentJSON],
        modification_request: Optional[Dict[str, Any]],
    ) -> StructuredJSONResult:
        # Step 1: Handle modification request
        if modification_request is not None and existing_json is not None:
            return self._handle_modification(
                existing_json, modification_request, extracted.raw_input
            )

        # Step 2: Validate component type
        component_type = extracted.component_type
        # Pydantic use_enum_values=True serialises enums as strings;
        # handle both str and Enum cases.
        comp_type_str = component_type.value if hasattr(component_type, "value") else str(component_type)
        if comp_type_str == PEComponentType.UNSUPPORTED.value:
            return StructuredJSONResult(
                success=True,
                json=StandardComponentJSON(
                    schema_version=JSONSchemaVersion.V1_0,
                    component_id=self._generate_component_id(extracted.raw_input or "", comp_type_str),
                    component_type="unsupported",
                    status=GenerationStatus.UNSUPPORTED,
                    units={"length": STANDARD_LENGTH_UNIT, "angle": STANDARD_ANGLE_UNIT},
                    parameters={},
                    features=[],
                    missing_parameters=[],
                    ambiguities=[
                        AmbiguityDetail(
                            issue="Component type is not supported by this application.",
                            suggested_resolution="Provide a request for a supported mechanical component.",
                        )
                    ],
                    assumptions=[],
                    metadata={
                        "source": "natural_language",
                        "model": extracted.model_version,
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    },
                ),
                raw_input=extracted.raw_input,
            )

        if not is_supported_component(comp_type_str):
            return StructuredJSONResult(
                success=False,
                json=None,
                error=unknown_component_error(comp_type_str),
                raw_input=extracted.raw_input,
            )

        # Step 3: Get component definition
        comp_def = get_component_definition(comp_type_str)
        if comp_def is None:
            return StructuredJSONResult(
                success=False,
                json=None,
                error=unknown_component_error(comp_type_str),
                raw_input=extracted.raw_input,
            )

        # Step 4: Normalise parameter names
        raw_params = self._extract_params_dict(extracted.parameters)
        normalised_params = normalise_parameters(raw_params)

        # Step 5: Check for conflicting mappings (multiple raw names -> same canonical)
        conflicts = self._detect_parameter_conflicts(raw_params, normalised_params)
        if conflicts:
            return StructuredJSONResult(
                success=False,
                json=None,
                error=conflicting_mapping_error(
                    field=conflicts[0],
                    value1=raw_params.get(conflicts[0], "unknown"),
                    value2=normalised_params.get(conflicts[0], "unknown"),
                ),
                raw_input=extracted.raw_input,
            )

        # Step 6: Normalise units and build StructuredParameter objects
        structured_params: Dict[str, StructuredParameter] = {}
        unit_issues: List[str] = []
        for pname, pval in normalised_params.items():
            param = self._build_structured_parameter(pname, pval)
            if param is None:
                unit_issues.append(pname)
                continue
            structured_params[pname] = param

        if unit_issues:
            return StructuredJSONResult(
                success=False,
                json=None,
                error=unknown_unit_error(
                    unit_str=", ".join(unit_issues),
                    recoverable=True,
                ),
                raw_input=extracted.raw_input,
            )

        # Step 7: Map features
        structured_features = map_features(
            [f.model_dump() if hasattr(f, "model_dump") else f for f in extracted.features]
        )
        structured_features = deduplicate_features(structured_features)

        # Step 8: Determine missing parameters
        required = get_required_parameters(comp_type_str)
        missing = [p for p in required if p not in structured_params]
        missing.extend(
            p for p in extracted.missing_parameters if p not in missing
        )

        # Step 9: Determine status
        status = self._determine_status(
            extracted.status, missing, extracted.ambiguities, structured_params
        )

        # Step 10: Build ambiguities
        ambiguities = self._build_ambiguities(
            extracted.ambiguities, extracted.assumptions, unit_issues
        )

        # Step 11: Build component ID
        component_id = self._generate_component_id(
            extracted.raw_input or "", comp_type_str
        )

        # Step 12: Construct StandardComponentJSON
        standard_json = StandardComponentJSON(
            schema_version=self.config.schema_version,
            component_id=component_id,
            component_type=comp_type_str,
            status=status,
            units={
                "length": STANDARD_LENGTH_UNIT,
                "angle": STANDARD_ANGLE_UNIT,
            },
            parameters=structured_params,
            features=structured_features,
            missing_parameters=missing,
            ambiguities=ambiguities,
            assumptions=list(extracted.assumptions),
            metadata={
                "source": "natural_language",
                "model": extracted.model_version,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "session_id": session_id,
            },
        )

        # Step 13: Pydantic validation (already validated by model construction)
        # Additional engineering consistency check
        validation_issues = self._validate_engineering_consistency(
            comp_type_str, structured_params
        )
        if validation_issues:
            standard_json.ambiguities.extend(
                [
                    AmbiguityDetail(
                        parameter=issue.get("parameter"),
                        issue=issue.get("message"),
                        provided_values=issue.get("provided_values"),
                    )
                    for issue in validation_issues
                ]
            )
            if status == GenerationStatus.SUCCESS:
                standard_json.status = GenerationStatus.CONFLICT

        return StructuredJSONResult(
            success=True,
            json=standard_json,
            raw_input=extracted.raw_input,
        )

    # ------------------------------------------------------------------
    # Modification handling
    # ------------------------------------------------------------------
    def _handle_modification(
        self,
        existing_json: StandardComponentJSON,
        modification_request: Dict[str, Any],
        raw_input: Optional[str],
    ) -> StructuredJSONResult:
        """Handle a modification request on an existing JSON."""
        operation = modification_request.get("operation", "modify")
        updated_parameters = modification_request.get("updated_parameters", {})
        updated_features = modification_request.get("updated_features")

        # Detect component reference
        if detect_component_reference(raw_input or "") and existing_json is None:
            return StructuredJSONResult(
                success=False,
                json=None,
                error=make_error(
                    error_type="unknown_component",
                    message="No existing component found to modify.",
                    recoverable=True,
                ),
                raw_input=raw_input,
            )

        # Apply modification
        try:
            modified = apply_modification(
                existing_json=existing_json,
                updated_parameters=updated_parameters,
                updated_features=updated_features,
                track_modifications=self.config.enable_modification_tracking,
            )
        except Exception as exc:
            return StructuredJSONResult(
                success=False,
                json=None,
                error=validation_error(
                    message=f"Modification failed: {exc}",
                    recoverable=True,
                ),
                raw_input=raw_input,
            )

        return StructuredJSONResult(
            success=True,
            json=modified,
            raw_input=raw_input,
        )

    # ------------------------------------------------------------------
    # Helper methods
    # ------------------------------------------------------------------
    def _extract_params_dict(
        self, extracted_params: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Convert extracted ParameterValue objects to a plain dict."""
        result: Dict[str, Any] = {}
        for pname, pval in extracted_params.items():
            if isinstance(pval, dict):
                result[pname] = pval.get("value", pval)
            elif hasattr(pval, "value"):
                result[pname] = {
                    "value": pval.value,
                    "unit": pval.unit,
                    "original_value": pval.original_value,
                    "original_unit": pval.original_unit,
                    "source_span": pval.source_span,
                }
            else:
                result[pname] = pval
        return result

    def _build_structured_parameter(
        self,
        name: str,
        raw_value: Any,
    ) -> Optional[StructuredParameter]:
        """Build a StructuredParameter from a raw value dict."""
        if isinstance(raw_value, dict):
            value = raw_value.get("value")
            unit = raw_value.get("unit", STANDARD_LENGTH_UNIT)
            original_value = raw_value.get("original_value")
            original_unit = raw_value.get("original_unit")
            source_span = raw_value.get("source_span")
        elif isinstance(raw_value, (int, float)):
            value = float(raw_value)
            unit = STANDARD_LENGTH_UNIT
            original_value = None
            original_unit = None
            source_span = None
        else:
            return None

        if value is None:
            return None

        # Normalise unit
        norm_unit = format_unit_for_json(unit)
        if norm_unit is None and not self.config.allow_unit_assumption:
            return None

        # Convert to standard length unit
        mm_value = to_standard_length(float(value), unit)
        if mm_value is None:
            mm_value = float(value)
            norm_unit = STANDARD_LENGTH_UNIT

        return StructuredParameter(
            value=mm_value,
            unit=norm_unit,
            original_value=original_value,
            original_unit=format_unit_for_json(original_unit),
            source_span=source_span,
        )

    def _detect_parameter_conflicts(
        self,
        raw_params: Dict[str, Any],
        normalised_params: Dict[str, Any],
    ) -> List[str]:
        """Detect if multiple raw parameter names map to the same canonical name
        with different values."""
        conflicts: List[str] = []
        # Build reverse mapping: canonical -> list of raw values
        canonical_values: Dict[str, List[Any]] = {}
        for raw_name, value in raw_params.items():
            canonical = normalise_parameter_name(raw_name)
            if canonical is None:
                continue
            canonical_values.setdefault(canonical, []).append(value)

        for canonical, values in canonical_values.items():
            if len(values) > 1:
                # Check if values differ
                first = values[0]
                for v in values[1:]:
                    if isinstance(first, (int, float)) and isinstance(v, (int, float)):
                        if abs(float(first) - float(v)) > 1e-9:
                            conflicts.append(canonical)
                            break
                    elif str(first) != str(v):
                        conflicts.append(canonical)
                        break
        return conflicts

    def _determine_status(
        self,
        extracted_status: PEEStatus,
        missing: List[str],
        ambiguities: List[str],
        params: Dict[str, StructuredParameter],
    ) -> GenerationStatus:
        """Determine the generation status."""
        if extracted_status in (PEEStatus.ERROR,):
            return GenerationStatus.ERROR
        if extracted_status == PEEStatus.CONFLICT:
            return GenerationStatus.CONFLICT
        if extracted_status == PEEStatus.AMBIGUOUS:
            return GenerationStatus.AMBIGUOUS
        if missing:
            return GenerationStatus.INCOMPLETE
        if ambiguities:
            return GenerationStatus.AMBIGUOUS
        return GenerationStatus.SUCCESS

    def _build_ambiguities(
        self,
        extracted_ambiguities: List[str],
        extracted_assumptions: List[str],
        unit_issues: List[str],
    ) -> List[AmbiguityDetail]:
        """Build AmbiguityDetail list from extracted data."""
        details: List[AmbiguityDetail] = []
        for amb in extracted_ambiguities:
            details.append(
                AmbiguityDetail(
                    parameter=None,
                    issue=amb,
                    provided_values=None,
                )
            )
        for issue in unit_issues:
            details.append(
                AmbiguityDetail(
                    parameter=issue,
                    issue=f"Unknown or ambiguous unit for parameter '{issue}'.",
                    provided_values=None,
                )
            )
        return details

    def _validate_engineering_consistency(
        self,
        component_type: str,
        params: Dict[str, StructuredParameter],
    ) -> List[Dict[str, Any]]:
        """Validate engineering consistency (e.g. inner < outer diameter)."""
        issues: List[Dict[str, Any]] = []

        outer = params.get("outer_diameter")
        inner = params.get("inner_diameter")
        if outer is not None and inner is not None:
            if inner.value >= outer.value:
                issues.append({
                    "parameter": "inner_diameter",
                    "message": f"inner_diameter ({inner.value} mm) must be less than outer_diameter ({outer.value} mm).",
                    "provided_values": {"outer_diameter": outer.value, "inner_diameter": inner.value},
                })

        return issues

    def _generate_component_id(
        self,
        raw_input: str,
        component_type: str,
    ) -> str:
        """Generate a deterministic component ID."""
        base = f"{component_type}:{raw_input}"
        short_hash = hashlib.sha256(base.encode("utf-8")).hexdigest()[:8]
        return f"component_{short_hash}"

    def get_stats(self) -> Dict[str, Any]:
        """Return generation telemetry."""
        return {
            "total_calls": self._calls,
            "success_count": self._success_count,
            "error_count": self._error_count,
        }


# ------------------------------------------------------------------
# Module-level convenience function
# ------------------------------------------------------------------
_default_generator: Optional[JSONGenerator] = None


def get_default_generator(
    config: Optional[GeneratorConfig] = None,
) -> JSONGenerator:
    """Return a singleton JSONGenerator (lazy initialised)."""
    global _default_generator
    if _default_generator is None:
        _default_generator = JSONGenerator(config=config)
    return _default_generator


def generate_standard_json(
    extracted_parameters: ExtractedParams,
    session_id: str = "default",
    existing_json: Optional[StandardComponentJSON] = None,
    modification_request: Optional[Dict[str, Any]] = None,
    config: Optional[GeneratorConfig] = None,
) -> StructuredJSONResult:
    """Convenience wrapper around JSONGenerator.generate."""
    generator = get_default_generator(config)
    return generator.generate(
        extracted_parameters=extracted_parameters,
        session_id=session_id,
        existing_json=existing_json,
        modification_request=modification_request,
    )


def serialise_to_json(
    standard_json: StandardComponentJSON,
) -> str:
    """Serialise a StandardComponentJSON to a JSON string."""
    return standard_json.model_dump_json(indent=2)


def parse_standard_json(
    json_str: str,
) -> StandardComponentJSON:
    """Parse a JSON string into a StandardComponentJSON."""
    return StandardComponentJSON.model_validate_json(json_str)

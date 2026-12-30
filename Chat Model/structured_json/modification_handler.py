"""
Modification handler module.

Handles updates to existing standardised JSON representations.
Supports partial modifications where only specified parameters change,
preserving unchanged parameters and features.
"""

from __future__ import annotations

from typing import Optional, Dict, Any, List
from datetime import datetime, timezone

from .schemas import (
    StandardComponentJSON,
    ModificationRecord,
    StructuredParameter,
    StructuredFeature,
    GenerationStatus,
)


def apply_modification(
    existing_json: StandardComponentJSON,
    updated_parameters: Dict[str, Any],
    updated_features: Optional[List[Dict[str, Any]]] = None,
    track_modifications: bool = True,
) -> StandardComponentJSON:
    """Apply modifications to an existing StandardComponentJSON.

    Preserves unchanged parameters and features. Only explicitly modified
    parameters are updated.

    Args:
        existing_json: The current standardised JSON representation.
        updated_parameters: Dictionary of parameter name -> new value.
        updated_features: Optional list of feature dicts to add/replace.
        track_modifications: Whether to record modification metadata.

    Returns:
        A new StandardComponentJSON with modifications applied.
    """
    modifications: List[ModificationRecord] = []
    timestamp = datetime.now(timezone.utc).isoformat()

    # Start with a copy of existing parameters
    new_parameters: Dict[str, StructuredParameter] = {}
    for pname, pval in existing_json.parameters.items():
        new_parameters[pname] = StructuredParameter(
            value=pval.value,
            unit=pval.unit,
            original_value=pval.original_value,
            original_unit=pval.original_unit,
            source_span=pval.source_span,
        )

    # Apply parameter updates
    for pname, new_val in updated_parameters.items():
        old_value = None
        if pname in new_parameters:
            old_value = new_parameters[pname].value

        # Convert to StructuredParameter
        if isinstance(new_val, dict):
            new_parameters[pname] = StructuredParameter(
                value=new_val.get("value", 0.0),
                unit=new_val.get("unit", existing_json.units.get("length", "mm")),
                original_value=new_val.get("original_value"),
                original_unit=new_val.get("original_unit"),
                source_span=new_val.get("source_span"),
            )
        elif isinstance(new_val, (int, float)):
            new_parameters[pname] = StructuredParameter(
                value=float(new_val),
                unit=existing_json.units.get("length", "mm"),
            )

        if track_modifications:
            modifications.append(
                ModificationRecord(
                    field=pname,
                    old_value=old_value,
                    new_value=new_parameters[pname].value,
                    timestamp=timestamp,
                )
            )

    # Handle features
    new_features: List[StructuredFeature] = list(existing_json.features)
    if updated_features:
        # Add new features, avoiding duplicates by type
        existing_types = {f.feature_type for f in new_features}
        for feat in updated_features:
            feat_type = feat.get("feature_type", "unknown")
            if feat_type not in existing_types:
                new_features.append(
                    StructuredFeature(
                        feature_type=feat_type,
                        parameters=feat.get("parameters", {}),
                        count=feat.get("count"),
                        positions=feat.get("positions"),
                        orientation=feat.get("orientation"),
                        description=feat.get("description"),
                    )
                )
                existing_types.add(feat_type)

    # Build the modified JSON
    modified = StandardComponentJSON(
        schema_version=existing_json.schema_version,
        component_id=existing_json.component_id,
        component_type=existing_json.component_type,
        status=existing_json.status,
        units=dict(existing_json.units),
        parameters=new_parameters,
        features=new_features,
        missing_parameters=list(existing_json.missing_parameters),
        ambiguities=list(existing_json.ambiguities),
        assumptions=list(existing_json.assumptions),
        modification_metadata=(
            list(existing_json.modification_metadata or []) + modifications
            if track_modifications and modifications
            else existing_json.modification_metadata
        ),
        metadata=dict(existing_json.metadata),
    )

    return modified


def detect_component_reference(
    user_input: str,
    existing_component_id: Optional[str] = None,
) -> bool:
    """Detect if a user input references an existing component.

    Looks for pronouns and references like "it", "that component",
    "the previous model", "this part".
    """
    if not user_input:
        return False

    text = user_input.lower()
    reference_cues = [
        "it", "that component", "the previous model", "this part",
        "the model", "the component", "its", "the existing",
        "modify it", "change it", "update it",
    ]
    return any(cue in text for cue in reference_cues)

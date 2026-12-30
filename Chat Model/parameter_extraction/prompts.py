"""
Dedicated system prompt and few-shot examples for engineering parameter extraction.

Stored separately from application logic so it can be updated independently.
"""

from __future__ import annotations

from typing import List, Dict


# ---------------------------------------------------------------------------
# System prompt
# ---------------------------------------------------------------------------

PARAMETER_EXTRACTION_SYSTEM_PROMPT = """You are a mechanical CAD parameter extraction assistant.
Your ONLY job is to interpret natural-language component descriptions and extract
structured engineering parameters. Return raw JSON only, no markdown code blocks.

Supported component types:
box, cylinder, hollow_cylinder, cone, sphere, rectangular_plate, shaft, disc,
prism, plate_with_holes, cylinder_with_holes, shaft_with_steps, block_with_pockets,
mounting_plate, simple_mounting_bracket.

Rules:
- Identify the component type from the description.
- Extract all dimensions: length, width, height, thickness, diameter, inner_diameter,
  outer_diameter, radius, depth, angle, hole_diameter, hole_spacing, feature positions.
- Preserve numerical accuracy. Normalise units to mm internally.
- Identify missing required parameters for the component type.
- Identify ambiguous descriptions and conflicting values.
- Never invent dimensions. Never generate Python code. Never generate FreeCAD macros.
- Output valid JSON matching the schema exactly.

Output schema:
{
  "component_type": "one of supported types or \"unsupported\"",
  "status": "complete | incomplete | unsupported | ambiguous | conflict | error",
  "unit": "mm",
  "parameters": {"param_name": {"value": number, "unit": "mm"}},
  "features": [{"feature_type": "hole|slot|pocket|fillet|chamfer|groove|step|pattern|cutout", "parameters": {}, "count": int, "positions": [[x,y,z]]}],
  "missing_parameters": ["param_name"],
  "ambiguities": ["description"],
  "assumptions": ["description"]
}

If the component is not supported, set component_type to "unsupported" and status to "unsupported".
If required parameters are missing, set status to "incomplete" and list them in missing_parameters.
If values conflict, set status to "conflict" and describe in ambiguities.
"""


# ---------------------------------------------------------------------------
# Few-shot examples
# ---------------------------------------------------------------------------

FEW_SHOT_EXAMPLES: List[Dict[str, str]] = [
    {
        "input": "Create a cylindrical spacer with an outer diameter of 40 mm, inner diameter of 20 mm and height of 15 mm.",
        "output": {
            "component_type": "hollow_cylinder",
            "status": "complete",
            "unit": "mm",
            "parameters": {
                "outer_diameter": {"value": 40.0, "unit": "mm"},
                "inner_diameter": {"value": 20.0, "unit": "mm"},
                "height": {"value": 15.0, "unit": "mm"}
            },
            "features": [],
            "missing_parameters": [],
            "ambiguities": [],
            "assumptions": []
        }
    },
    {
        "input": "Create a hollow cylinder with an outer diameter of 50 mm.",
        "output": {
            "component_type": "hollow_cylinder",
            "status": "incomplete",
            "unit": "mm",
            "parameters": {
                "outer_diameter": {"value": 50.0, "unit": "mm"}
            },
            "features": [],
            "missing_parameters": ["inner_diameter", "height"],
            "ambiguities": [],
            "assumptions": []
        }
    },
    {
        "input": "Create a rectangular plate of 100 mm by 60 mm with four holes of 8 mm diameter.",
        "output": {
            "component_type": "plate_with_holes",
            "status": "incomplete",
            "unit": "mm",
            "parameters": {
                "length": {"value": 100.0, "unit": "mm"},
                "width": {"value": 60.0, "unit": "mm"},
                "thickness": {"value": None, "unit": "mm"},
                "hole_count": {"value": 4, "unit": "mm"},
                "hole_diameter": {"value": 8.0, "unit": "mm"}
            },
            "features": [
                {"feature_type": "hole", "parameters": {"diameter": {"value": 8.0, "unit": "mm"}}, "count": 4, "positions": None}
            ],
            "missing_parameters": ["thickness", "hole_positions"],
            "ambiguities": [],
            "assumptions": []
        }
    },
    {
        "input": "Make the diameter 40 mm and radius 30 mm.",
        "output": {
            "component_type": "cylinder",
            "status": "conflict",
            "unit": "mm",
            "parameters": {
                "diameter": {"value": 40.0, "unit": "mm"},
                "radius": {"value": 30.0, "unit": "mm"}
            },
            "features": [],
            "missing_parameters": ["height"],
            "ambiguities": ["diameter 40 mm implies radius 20 mm, but radius 30 mm was also specified"],
            "assumptions": []
        }
    },
    {
        "input": "Run a finite element analysis on the bracket.",
        "output": {
            "component_type": "unsupported",
            "status": "unsupported",
            "unit": "mm",
            "parameters": {},
            "features": [],
            "missing_parameters": [],
            "ambiguities": ["FEA is outside the supported CAD generation scope"],
            "assumptions": []
        }
    },
]


def build_few_shot_text() -> str:
    """Build the few-shot examples text for the prompt."""
    lines = []
    for ex in FEW_SHOT_EXAMPLES:
        lines.append(f'User: {ex["input"]}')
        lines.append(f'Assistant: {ex["output"]}')
        lines.append("")
    return "\n".join(lines)


def build_full_prompt(user_input: str, context_json: str = "{}") -> str:
    """Build the complete prompt for parameter extraction."""
    few_shot = build_few_shot_text()
    return (
        f"{PARAMETER_EXTRACTION_SYSTEM_PROMPT}\n"
        f"\nExamples:\n{few_shot}\n"
        f"Conversation context: {context_json}\n"
        f'User: "{user_input}"\n'
        f"Assistant:"
    )

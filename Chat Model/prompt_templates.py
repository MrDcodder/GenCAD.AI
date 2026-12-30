"""
Engineering Prompt Templates - Phase 3: LLM Infrastructure
Specialized prompts for CAD/engineering tasks with structured output.
"""

from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
from enum import Enum


class TaskType(Enum):
    REQUIREMENT_EXTRACTION = "requirement_extraction"
    CAD_PLANNING = "cad_planning"
    COMMAND_GENERATION = "command_generation"
    ERROR_CORRECTION = "error_correction"
    DESIGN_MODIFICATION = "design_modification"
    QUESTION_GENERATION = "question_generation"
    GEOMETRY_REASONING = "geometry_reasoning"
    MATERIAL_SELECTION = "material_selection"


@dataclass
class PromptTemplate:
    """A structured prompt template with schema."""
    name: str
    task_type: TaskType
    system_prompt: str
    user_template: str
    output_schema: Dict[str, Any]
    examples: List[Dict[str, Any]] = field(default_factory=list)
    grammar: Optional[str] = None  # GBNF grammar for constrained generation


# System prompt shared across all engineering tasks
ENGINEERING_SYSTEM = """You are an expert mechanical engineer and FreeCAD automation specialist.
Your role is to convert natural language engineering requirements into precise, executable CAD operations.

Key principles:
- Always output valid JSON matching the specified schema exactly
- Use metric units (mm) unless otherwise specified
- Be precise with dimensions, tolerances, and feature parameters
- Follow FreeCAD PartDesign workbench conventions
- Consider manufacturability and standard practices
- If information is missing, mark fields as null rather than guessing"""


# ============================================================
# 1. REQUIREMENT EXTRACTION
# ============================================================
REQUIREMENT_EXTRACTION = PromptTemplate(
    name="extract_requirements",
    task_type=TaskType.REQUIREMENT_EXTRACTION,
    system_prompt=ENGINEERING_SYSTEM + """

Extract structured engineering requirements from user descriptions.
Only include explicitly mentioned or clearly implied values.
Use null for unspecified values.""",
    user_template="User request: {prompt}\n\nExtract requirements as JSON.",
    output_schema={
        "type": "object",
        "properties": {
            "part_type": {"type": ["string", "null"], "enum": ["plate", "bracket", "shaft", "hole_pattern", "custom", None]},
            "dimensions": {
                "type": "object",
                "properties": {
                    "width": {"type": ["number", "null"]},
                    "height": {"type": ["number", "null"]},
                    "thickness": {"type": ["number", "null"]},
                    "diameter": {"type": ["number", "null"]},
                    "length": {"type": ["number", "null"]}
                }
            },
            "holes": {
                "type": "object",
                "properties": {
                    "diameter": {"type": ["number", "null"]},
                    "count": {"type": ["integer", "null"]},
                    "pattern": {"type": ["string", "null"], "enum": ["grid", "circle", "linear", None]},
                    "spacing": {"type": ["number", "null"]},
                    "positions": {"type": ["array", "null"], "items": {"type": "array", "items": {"type": "number"}}}
                }
            },
            "features": {
                "type": "object",
                "properties": {
                    "fillet_radius": {"type": ["number", "null"]},
                    "chamfer_distance": {"type": ["number", "null"]},
                    "keyway": {"type": ["boolean", "null"]},
                    "thread": {"type": ["string", "null"]}
                }
            },
            "material": {"type": ["string", "null"]},
            "manufacturing": {"type": ["string", "null"], "enum": ["cnc", "3d_print", "sheet_metal", "casting", None]},
            "tolerances": {"type": "object"},
            "load_requirements": {"type": ["string", "null"]},
            "assembly_constraints": {"type": ["string", "null"]}
        },
        "required": ["part_type", "dimensions", "holes", "features", "material", "manufacturing", "tolerances", "load_requirements", "assembly_constraints"]
    },
    examples=[
        {
            "input": "Create a 100x80x6 mounting plate with four M5 holes at corners",
            "output": {
                "part_type": "plate",
                "dimensions": {"width": 100, "height": 80, "thickness": 6, "diameter": None, "length": None},
                "holes": {"diameter": 5, "count": 4, "pattern": "grid", "spacing": None, "positions": [[-40, -30, 0], [40, -30, 0], [-40, 30, 0], [40, 30, 0]]},
                "features": {"fillet_radius": None, "chamfer_distance": None, "keyway": False, "thread": None},
                "material": None,
                "manufacturing": None,
                "tolerances": {},
                "load_requirements": None,
                "assembly_constraints": None
            }
        }
    ]
)


# ============================================================
# 2. CAD PLANNING (Operation Sequence)
# ============================================================
CAD_PLANNING = PromptTemplate(
    name="plan_cad_sequence",
    task_type=TaskType.CAD_PLANNING,
    system_prompt=ENGINEERING_SYSTEM + """

Plan the sequence of FreeCAD operations to create the part.
Output a step-by-step plan with operation types and key parameters.
Each step should be executable by the FreeCAD controller.""",
    user_template="Requirements: {requirements_json}\n\nPlan the CAD operation sequence.",
    output_schema={
        "type": "object",
        "properties": {
            "plan": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "step": {"type": "integer"},
                        "operation": {"type": "string"},
                        "description": {"type": "string"},
                        "key_parameters": {"type": "object"},
                        "depends_on": {"type": "array", "items": {"type": "integer"}}
                    },
                    "required": ["step", "operation", "description", "key_parameters", "depends_on"]
                }
            },
            "estimated_features": {"type": "integer"},
            "complexity": {"type": "string", "enum": ["simple", "moderate", "complex"]}
        },
        "required": ["plan", "estimated_features", "complexity"]
    },
    examples=[]
)


# ============================================================
# 3. COMMAND GENERATION (FreeCAD JSON Commands)
# ============================================================
COMMAND_GENERATION = PromptTemplate(
    name="generate_commands",
    task_type=TaskType.COMMAND_GENERATION,
    system_prompt=ENGINEERING_SYSTEM + """

Generate executable FreeCAD command JSON from a CAD plan.
Each command must have "operation" and "parameters" fields.
Use the exact parameter names expected by the FreeCAD controller.""",
    user_template="CAD Plan: {plan_json}\n\nGenerate the FreeCAD command sequence as JSON.",
    output_schema={
        "type": "object",
        "properties": {
            "commands": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "operation": {"type": "string"},
                        "parameters": {"type": "object"}
                    },
                    "required": ["operation", "parameters"]
                }
            }
        },
        "required": ["commands"]
    },
    examples=[]
)


# ============================================================
# 4. ERROR CORRECTION
# ============================================================
ERROR_CORRECTION = PromptTemplate(
    name="correct_error",
    task_type=TaskType.ERROR_CORRECTION,
    system_prompt=ENGINEERING_SYSTEM + """

Analyze FreeCAD errors and generate corrected commands.
Common errors: invalid sketch, failed boolean, fillet failure, missing support, wrong parameters.""",
    user_template="Failed command: {command_json}\nFreeCAD error: {error_message}\nCurrent document state: {doc_state}\n\nGenerate corrected command(s).",
    output_schema={
        "type": "object",
        "properties": {
            "analysis": {"type": "string"},
            "root_cause": {"type": "string"},
            "corrected_commands": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "operation": {"type": "string"},
                        "parameters": {"type": "object"}
                    },
                    "required": ["operation", "parameters"]
                }
            },
            "retry_count": {"type": "integer", "default": 1}
        },
        "required": ["analysis", "root_cause", "corrected_commands", "retry_count"]
    },
    examples=[]
)


# ============================================================
# 5. DESIGN MODIFICATION
# ============================================================
DESIGN_MODIFICATION = PromptTemplate(
    name="modify_design",
    task_type=TaskType.DESIGN_MODIFICATION,
    system_prompt=ENGINEERING_SYSTEM + """

Modify an existing CAD design based on user request.
Understand the current feature tree and generate modification commands.""",
    user_template="Current design: {current_design_json}\nModification request: {modification_prompt}\n\nGenerate modification commands.",
    output_schema={
        "type": "object",
        "properties": {
            "analysis": {"type": "string"},
            "affected_features": {"type": "array", "items": {"type": "string"}},
            "commands": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "operation": {"type": "string"},
                        "parameters": {"type": "object"}
                    },
                    "required": ["operation", "parameters"]
                }
            }
        },
        "required": ["analysis", "affected_features", "commands"]
    },
    examples=[]
)


# ============================================================
# 6. QUESTION GENERATION (Clarification)
# ============================================================
QUESTION_GENERATION = PromptTemplate(
    name="generate_questions",
    task_type=TaskType.QUESTION_GENERATION,
    system_prompt=ENGINEERING_SYSTEM + """

Identify the highest-impact missing information from requirements.
Generate ONE focused question at a time, prioritized by impact on design.""",
    user_template="Current requirements: {requirements_json}\n\nGenerate the single most important clarifying question.",
    output_schema={
        "type": "object",
        "properties": {
            "question": {"type": "string"},
            "field": {"type": "string"},
            "impact": {"type": "string", "enum": ["critical", "high", "medium", "low"]},
            "reason": {"type": "string"},
            "suggested_options": {"type": "array", "items": {"type": "string"}}
        },
        "required": ["question", "field", "impact", "reason", "suggested_options"]
    },
    examples=[]
)


# ============================================================
# 7. GEOMETRY REASONING
# ============================================================
GEOMETRY_REASONING = PromptTemplate(
    name="geometry_reasoning",
    task_type=TaskType.GEOMETRY_REASONING,
    system_prompt=ENGINEERING_SYSTEM + """

Perform geometric reasoning to derive dimensions, clearances, or positions.
Use engineering principles, not guesswork.""",
    user_template="Problem: {problem_description}\nKnown parameters: {known_params_json}\n\nCalculate the unknown values.",
    output_schema={
        "type": "object",
        "properties": {
            "analysis": {"type": "string"},
            "calculations": {"type": "array", "items": {"type": "string"}},
            "results": {"type": "object"},
            "assumptions": {"type": "array", "items": {"type": "string"}},
            "confidence": {"type": "number", "minimum": 0, "maximum": 1}
        },
        "required": ["analysis", "calculations", "results", "assumptions", "confidence"]
    },
    examples=[]
)


# ============================================================
# 8. MATERIAL SELECTION
# ============================================================
MATERIAL_SELECTION = PromptTemplate(
    name="select_material",
    task_type=TaskType.MATERIAL_SELECTION,
    system_prompt=ENGINEERING_SYSTEM + """

Recommend materials based on mechanical requirements, manufacturing method, and environment.
Consider: strength, stiffness, weight, corrosion, cost, machinability.""",
    user_template="Requirements: {requirements_json}\n\nRecommend suitable materials with justification.",
    output_schema={
        "type": "object",
        "properties": {
            "recommendations": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "material": {"type": "string"},
                        "grade": {"type": "string"},
                        "justification": {"type": "string"},
                        "properties": {
                            "type": "object",
                            "properties": {
                                "yield_strength_mpa": {"type": "number"},
                                "ultimate_strength_mpa": {"type": "number"},
                                "elastic_modulus_gpa": {"type": "number"},
                                "density_g_cm3": {"type": "number"},
                                "machinability": {"type": "string"}
                            }
                        }
                    },
                    "required": ["material", "grade", "justification", "properties"]
                }
            },
            "primary_recommendation": {"type": "string"}
        },
        "required": ["recommendations", "primary_recommendation"]
    },
    examples=[]
)


# ============================================================
# QWEN-SPECIFIC: GBNF Grammar for CAD Command JSON
# ============================================================
QWEN_CAD_COMMAND_GBNF = """
root ::= whitespace* "{" whitespace* "\"commands\"" whitespace* ":" whitespace* array whitespace* "}" whitespace*
array ::= "[" whitespace* (object ("," whitespace* object)*)? whitespace* "]"
object ::= "{" whitespace* "\"operation\"" whitespace* ":" whitespace* string whitespace* "," whitespace* "\"parameters\"" whitespace* ":" whitespace* object_params whitespace* "}" whitespace*
object_params ::= "{" whitespace* (string_pair ("," whitespace* string_pair)*)? whitespace* "}"
string_pair ::= string whitespace* ":" whitespace* value
value ::= string | number | object | array | "true" | "false" | "null"
string ::= '"' ([^"\\] | '\\\\' ['"\\\\/bfnrt] | '\\\\u' [0-9a-fA-F]{4})* '"'
number ::= "-"? [0-9]+ ("." [0-9]+)? ([eE] [-+]? [0-9]+)?
whitespace ::= [ \t\n\r]*
"""

# Qwen-optimized command generation template with GBNF grammar
QWEN_COMMAND_GENERATION = PromptTemplate(
    name="qwen_generate_commands",
    task_type=TaskType.COMMAND_GENERATION,
    system_prompt=QWEN_CAD_SYSTEM_PROMPT if 'QWEN_CAD_SYSTEM_PROMPT' in dir() else ENGINEERING_SYSTEM + """

Generate executable FreeCAD command JSON from natural language.
Each command must have "operation" and "parameters" fields.
Use exact parameter names from the FreeCAD controller schema.
Output raw JSON only, no markdown code blocks.""",
    user_template="""User request: {prompt}

Available operations (with required parameters):
- create_document: {{"name": "string"}}
- create_body: {{"body_name": "string"}}
- create_sketch: {{"id": "string", "body_name": "string"}}
- add_rectangle: {{"center": [x,y,z], "width": float, "height": float, "sketch_name": "string"}}
- add_circle: {{"center": [x,y,z], "radius": float, "sketch_name": "string"}}
- add_line: {{"start_point": [x,y,z], "end_point": [x,y,z], "sketch_name": "string"}}
- pad: {{"sketch": "string", "length": float, "direction": [x,y,z], "body_name": "string"}}
- pocket: {{"sketch": "string", "length": float, "direction": [x,y,z], "body_name": "string"}}
- hole: {{"diameter": float, "positions": [[x,y,z]], "body_name": "string"}}
- revolve: {{"sketch": "string", "angle": float, "axis": [x,y,z], "body_name": "string"}}
- fillet: {{"edge_indices": [int], "radius": float, "body_name": "string"}}
- chamfer: {{"edge_indices": [int], "distance": float, "body_name": "string"}}
- export_stl: {{"object_name": "string", "file_path": "string"}}

Generate a complete command sequence. Output ONLY valid JSON with a "commands" array.""",
    output_schema={
        "type": "object",
        "properties": {
            "commands": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "operation": {"type": "string"},
                        "parameters": {"type": "object"}
                    },
                    "required": ["operation", "parameters"]
                }
            }
        },
        "required": ["commands"]
    },
    examples=[],
    grammar=QWEN_CAD_COMMAND_GBNF,
)


# Registry of all templates
TEMPLATES = {
    t.name: t for t in [
        REQUIREMENT_EXTRACTION,
        CAD_PLANNING,
        COMMAND_GENERATION,
        QWEN_COMMAND_GENERATION,
        ERROR_CORRECTION,
        DESIGN_MODIFICATION,
        QUESTION_GENERATION,
        GEOMETRY_REASONING,
        MATERIAL_SELECTION,
    ]
}


def get_template(name: str) -> Optional[PromptTemplate]:
    """Get a prompt template by name."""
    return TEMPLATES.get(name)


def format_prompt(template: PromptTemplate, **kwargs) -> str:
    """Format a prompt template with variables."""
    return template.user_template.format(**kwargs)


def get_system_prompt(template: PromptTemplate) -> str:
    """Get the system prompt for a template."""
    return template.system_prompt


if __name__ == "__main__":
    import json
    
    # Show all templates
    for name, t in TEMPLATES.items():
        print(f"\n{'='*60}")
        print(f"Template: {name}")
        print(f"Task: {t.task_type.value}")
        print(f"Schema: {json.dumps(t.output_schema, indent=2)[:500]}...")
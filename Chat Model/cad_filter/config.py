"""
Configuration for the CAD-domain filter.

Contains configurable dictionaries, regex patterns, and keyword sets used by
the rule-based classifier (Stage B). All dictionaries are externalised so they
can be edited without changing code.
"""

from __future__ import annotations

import re
from typing import Dict, List, Set

from .schemas import FilterConfig, ClassificationLabel, DecisionLabel


# ---------------------------------------------------------------------------
# Stage B: Rule-based detection dictionaries
# ---------------------------------------------------------------------------

GEOMETRIC_ENTITIES: Dict[str, List[str]] = {
    "box": ["box", "rectangular box", "cuboid"],
    "cylinder": ["cylinder", "cylindrical"],
    "hollow_cylinder": ["hollow cylinder", "hollow cylindrical", "tube"],
    "cone": ["cone", "conical"],
    "sphere": ["sphere", "spherical", "ball"],
    "prism": ["prism", "prismatic"],
    "plate": ["plate", "mounting plate", "base plate"],
    "bracket": ["bracket", "l-bracket", "mounting bracket", "angle bracket"],
    "shaft": ["shaft", "axle", "spindle"],
    "mounting_component": ["mounting", "fixture", "jig", "stand", "support"],
}

GEOMETRIC_OPERATIONS: Dict[str, List[str]] = {
    "extrude": ["extrude", "extrusion", "pad"],
    "revolve": ["revolve", "revolution", "rotate"],
    "cut": ["cut", "pocket", "hole", "bore"],
    "fuse": ["fuse", "union", "boolean", "combine"],
    "fillet": ["fillet", "round", "radius edge"],
    "chamfer": ["chamfer", "bevel"],
    "pocket": ["pocket", "cavity", "recess"],
    "hole": ["hole", "through hole", "blind hole", "mounting hole"],
    "loft": ["loft"],
    "pattern": ["pattern", "array", "linear pattern", "circular pattern"],
}

ENGINEERING_PARAMETERS: Dict[str, List[str]] = {
    "diameter": ["diameter", "dia", "ø", "outer diameter", "inner diameter", "bore"],
    "radius": ["radius", "r=", "r "],
    "height": ["height", "tall", "thickness"],
    "width": ["width", "wide"],
    "length": ["length", "long"],
    "thickness": ["thickness", "thick", "wall thickness"],
    "depth": ["depth", "deep"],
    "angle": ["angle", "degree", "°", "deg"],
    "tolerance": ["tolerance", "±", "mm tolerance"],
    "hole_spacing": ["hole spacing", "pitch", "spacing", "center distance"],
}

CAD_TERMINOLOGY: Dict[str, List[str]] = {
    "sketch": ["sketch", "profile", "outline"],
    "solid": ["solid", "3d solid", "brep", "boundary representation"],
    "face": ["face", "surface"],
    "edge": ["edge"],
    "wire": ["wire"],
    "shell": ["shell"],
    "parametric": ["parametric", "parameter", "dimension-driven"],
}

# Intent-action verbs that indicate CAD creation / modification / query
CAD_VERBS: List[str] = [
    "create", "make", "build", "design", "model", "draw", "generate",
    "modify", "change", "alter", "update", "edit", "resize", "resize",
    "extrude", "revolve", "cut", "fillet", "chamfer", "pocket", "hole",
    "calculate", "compute", "determine", "find", "what is", "how to",
    "troubleshoot", "fix", "repair", "debug", "resolve",
]

# Non-CAD / general-purpose signals that should trigger rejection
NON_CAD_SIGNALS: Dict[str, List[str]] = {
    "general_chat": ["hello", "hi", "hey", "good morning", "good afternoon",
                     "how are you", "who are you", "what are you", "thanks",
                     "thank you", "bye", "goodbye"],
    "general_programming": ["write a python program", "write code", "script",
                            "program to", "coding", "software development",
                            "api", "database query", "website", "app"],
    "creative_3d": ["image generation", "text to 3d", "nerf", "gaussian splatting",
                    "artistic 3d", "sculpt", "blender character", "game asset"],
    "simulation": ["fea", "finite element", "simulation", "stress analysis",
                   "thermal analysis", "cfd", "manufacturing process planning",
                   "cnc programming", "g-code"],
    "entertainment": ["joke", "story", "poem", "song", "movie", "game",
                      "music", "movie recommendation"],
}

# CAD-adjacent but UNSUPPORTED capabilities
UNSUPPORTED_CAD_SIGNALS: Dict[str, List[str]] = {
    "fea_simulation": ["fea", "finite element", "structural analysis",
                       "stress analysis", "thermal analysis", "cfd",
                       "fluid dynamics", "multiphysics"],
    "manufacturing_planning": ["manufacturing process planning", "cnc programming",
                               "g-code", "toolpath", "machining strategy",
                               "injection molding design", "casting simulation"],
    "text_to_3d_asset": ["text to 3d", "image to 3d", "nerf", "gaussian splatting",
                         "photogrammetry", "3d scan to mesh"],
    "artistic_modelling": ["sculpt", "character modelling", "organic modelling",
                           "digital sculpting", "game asset", "blender sculpt"],
}

# CAD domain positive signals (weak indicators, not decisive alone)
CAD_DOMAIN_SIGNALS: List[str] = [
    "mm", "millimeter", "centimeter", "cm", "meter", "m ",
    "freecad", "occt", "opencascade", "stl", "step", "iges",
    "parametric", "dimension", "tolerance", "assembly",
    "constraint", "sketch", "solid", "feature",
]


def compile_patterns(dictionary: Dict[str, List[str]]) -> Dict[str, re.Pattern]:
    """Compile case-insensitive regex patterns for each dictionary entry."""
    compiled: Dict[str, re.Pattern] = {}
    for key, terms in dictionary.items():
        # Escape terms, sort by length descending so longer matches win
        escaped = sorted((re.escape(t) for t in terms), key=len, reverse=True)
        pattern = r"\b(?:" + "|".join(escaped) + r")\b" if escaped else r"\b\b"
        compiled[key] = re.compile(pattern, re.IGNORECASE)
    return compiled


# Pre-compiled rule patterns
ENTITY_PATTERNS = compile_patterns(GEOMETRIC_ENTITIES)
OPERATION_PATTERNS = compile_patterns(GEOMETRIC_OPERATIONS)
PARAMETER_PATTERNS = compile_patterns(ENGINEERING_PARAMETERS)
CAD_TERM_PATTERNS = compile_patterns(CAD_TERMINOLOGY)
NON_CAD_PATTERNS = compile_patterns(NON_CAD_SIGNALS)
UNSUPPORTED_CAD_PATTERNS = compile_patterns(UNSUPPORTED_CAD_SIGNALS)

# Default filter configuration instance
DEFAULT_FILTER_CONFIG = FilterConfig()

"""
Component registry for the missing parameter detection module.

Defines the supported mechanical component library and the required/optional
parameters for each component type. This registry is configurable so additional
components can be introduced later without changing the detection algorithm.

The registry follows the same structure as the parameter_extraction component_registry,
but is independent and can be maintained separately for the detection use case.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Set, Optional

from .schemas import ComponentType


@dataclass
class ComponentDefinition:
    """Definition of a supported component type."""
    component_type: ComponentType
    display_name: str
    required_parameters: List[str] = field(default_factory=list)
    optional_parameters: List[str] = field(default_factory=list)
    feature_parameters: List[str] = field(default_factory=list)
    description: str = ""
    engineering_constraints: List[str] = field(default_factory=list)

    def all_parameters(self) -> List[str]:
        """Return all known parameters for this component."""
        return self.required_parameters + self.optional_parameters + self.feature_parameters

    def is_required(self, param_name: str) -> bool:
        """Check if a parameter is required for this component."""
        return param_name in self.required_parameters

    def is_optional(self, param_name: str) -> bool:
        """Check if a parameter is optional for this component."""
        return param_name in self.optional_parameters

    def is_feature(self, param_name: str) -> bool:
        """Check if a parameter is a feature parameter for this component."""
        return param_name in self.feature_parameters


# ---------------------------------------------------------------------------
# Component parameter definitions
# ---------------------------------------------------------------------------

COMPONENT_REGISTRY: Dict[ComponentType, ComponentDefinition] = {
    ComponentType.BOX: ComponentDefinition(
        component_type=ComponentType.BOX,
        display_name="Rectangular Box",
        required_parameters=["length", "width", "height"],
        optional_parameters=["material", "tolerance"],
        description="A solid rectangular box (cuboid).",
    ),
    ComponentType.CYLINDER: ComponentDefinition(
        component_type=ComponentType.CYLINDER,
        display_name="Solid Cylinder",
        required_parameters=["diameter", "height"],
        optional_parameters=["material", "tolerance"],
        description="A solid cylindrical shaft/rod.",
    ),
    ComponentType.HOLLOW_CYLINDER: ComponentDefinition(
        component_type=ComponentType.HOLLOW_CYLINDER,
        display_name="Hollow Cylinder",
        required_parameters=["outer_diameter", "inner_diameter", "height"],
        optional_parameters=["material", "tolerance"],
        description="A hollow cylindrical tube/sleeve.",
        engineering_constraints=["inner_diameter < outer_diameter", "inner_diameter > 0"],
    ),
    ComponentType.CONE: ComponentDefinition(
        component_type=ComponentType.CONE,
        display_name="Cone",
        required_parameters=["base_diameter", "height"],
        optional_parameters=["top_diameter", "material", "tolerance"],
        description="A cone or frustum.",
    ),
    ComponentType.SPHERE: ComponentDefinition(
        component_type=ComponentType.SPHERE,
        display_name="Sphere",
        required_parameters=["diameter"],
        optional_parameters=["material", "tolerance"],
        description="A solid sphere.",
    ),
    ComponentType.RECTANGULAR_PLATE: ComponentDefinition(
        component_type=ComponentType.RECTANGULAR_PLATE,
        display_name="Rectangular Plate",
        required_parameters=["length", "width", "thickness"],
        optional_parameters=["material", "tolerance"],
        description="A flat rectangular plate.",
    ),
    ComponentType.SHAFT: ComponentDefinition(
        component_type=ComponentType.SHAFT,
        display_name="Shaft",
        required_parameters=["diameter", "length"],
        optional_parameters=["material", "tolerance"],
        description="A cylindrical shaft.",
    ),
    ComponentType.DISC: ComponentDefinition(
        component_type=ComponentType.DISC,
        display_name="Disc",
        required_parameters=["diameter", "thickness"],
        optional_parameters=["material", "tolerance"],
        description="A flat circular disc.",
    ),
    ComponentType.PRISM: ComponentDefinition(
        component_type=ComponentType.PRISM,
        display_name="Prism",
        required_parameters=["base_type", "base_dimension", "height"],
        optional_parameters=["material", "tolerance"],
        description="A prism with a polygonal base.",
    ),
    ComponentType.PLATE_WITH_HOLES: ComponentDefinition(
        component_type=ComponentType.PLATE_WITH_HOLES,
        display_name="Plate with Holes",
        required_parameters=["length", "width", "thickness", "hole_count", "hole_diameter"],
        optional_parameters=["hole_positions", "material", "tolerance"],
        feature_parameters=["holes"],
        description="A rectangular plate with holes.",
        engineering_constraints=["hole_diameter <= min(length, width)"],
    ),
    ComponentType.CYLINDER_WITH_HOLES: ComponentDefinition(
        component_type=ComponentType.CYLINDER_WITH_HOLES,
        display_name="Cylinder with Holes",
        required_parameters=["diameter", "height", "hole_count", "hole_diameter"],
        optional_parameters=["hole_positions", "material", "tolerance"],
        feature_parameters=["holes"],
        description="A cylinder with holes.",
    ),
    ComponentType.SHAFT_WITH_STEPS: ComponentDefinition(
        component_type=ComponentType.SHAFT_WITH_STEPS,
        display_name="Stepped Shaft",
        required_parameters=["sections"],
        optional_parameters=["material", "tolerance"],
        feature_parameters=["steps"],
        description="A shaft with multiple diameter sections.",
    ),
    ComponentType.BLOCK_WITH_POCKETS: ComponentDefinition(
        component_type=ComponentType.BLOCK_WITH_POCKETS,
        display_name="Block with Pockets",
        required_parameters=["length", "width", "thickness", "pocket_count"],
        optional_parameters=["pocket_dimensions", "pocket_positions", "material", "tolerance"],
        feature_parameters=["pockets"],
        description="A rectangular block with pockets.",
    ),
    ComponentType.MOUNTING_PLATE: ComponentDefinition(
        component_type=ComponentType.MOUNTING_PLATE,
        display_name="Mounting Plate",
        required_parameters=["length", "width", "thickness", "hole_count", "hole_diameter"],
        optional_parameters=["hole_positions", "material", "tolerance"],
        feature_parameters=["holes"],
        description="A mounting plate with bolt holes.",
    ),
    ComponentType.SIMPLE_MOUNTING_BRACKET: ComponentDefinition(
        component_type=ComponentType.SIMPLE_MOUNTING_BRACKET,
        display_name="Simple Mounting Bracket",
        required_parameters=["length", "width", "thickness", "leg_width", "hole_count", "hole_diameter"],
        optional_parameters=["hole_positions", "material", "tolerance"],
        feature_parameters=["holes"],
        description="An L-shaped mounting bracket.",
    ),
}


# ---------------------------------------------------------------------------
# Synonyms mapping for component identification
# ---------------------------------------------------------------------------

COMPONENT_SYNONYMS: Dict[str, ComponentType] = {
    # Box
    "box": ComponentType.BOX,
    "rectangular box": ComponentType.BOX,
    "cuboid": ComponentType.BOX,
    "rectangular block": ComponentType.BOX,
    # Cylinder
    "cylinder": ComponentType.CYLINDER,
    "solid cylinder": ComponentType.CYLINDER,
    "cylindrical rod": ComponentType.CYLINDER,
    "round bar": ComponentType.CYLINDER,
    # Hollow cylinder
    "hollow cylinder": ComponentType.HOLLOW_CYLINDER,
    "tube": ComponentType.HOLLOW_CYLINDER,
    "sleeve": ComponentType.HOLLOW_CYLINDER,
    "spacer": ComponentType.HOLLOW_CYLINDER,
    "bush": ComponentType.HOLLOW_CYLINDER,
    "bushing": ComponentType.HOLLOW_CYLINDER,
    "hollow shaft": ComponentType.HOLLOW_CYLINDER,
    # Cone
    "cone": ComponentType.CONE,
    "conical": ComponentType.CONE,
    "frustum": ComponentType.CONE,
    # Sphere
    "sphere": ComponentType.SPHERE,
    "ball": ComponentType.SPHERE,
    "spherical": ComponentType.SPHERE,
    # Rectangular plate
    "rectangular plate": ComponentType.RECTANGULAR_PLATE,
    "plate": ComponentType.RECTANGULAR_PLATE,
    "flat plate": ComponentType.RECTANGULAR_PLATE,
    # Shaft
    "shaft": ComponentType.SHAFT,
    "axle": ComponentType.SHAFT,
    "spindle": ComponentType.SHAFT,
    # Disc
    "disc": ComponentType.DISC,
    "disk": ComponentType.DISC,
    "circular plate": ComponentType.DISC,
    # Prism
    "prism": ComponentType.PRISM,
    # Plate with holes
    "plate with holes": ComponentType.PLATE_WITH_HOLES,
    "perforated plate": ComponentType.PLATE_WITH_HOLES,
    "mounting plate": ComponentType.MOUNTING_PLATE,
    # Cylinder with holes
    "cylinder with holes": ComponentType.CYLINDER_WITH_HOLES,
    # Shaft with steps
    "shaft with steps": ComponentType.SHAFT_WITH_STEPS,
    "stepped shaft": ComponentType.SHAFT_WITH_STEPS,
    # Block with pockets
    "block with pockets": ComponentType.BLOCK_WITH_POCKETS,
    # Simple mounting bracket
    "simple mounting bracket": ComponentType.SIMPLE_MOUNTING_BRACKET,
    "l-bracket": ComponentType.SIMPLE_MOUNTING_BRACKET,
    "angle bracket": ComponentType.SIMPLE_MOUNTING_BRACKET,
    "mounting bracket": ComponentType.SIMPLE_MOUNTING_BRACKET,
}


# ---------------------------------------------------------------------------
# Public API helpers
# ---------------------------------------------------------------------------

def get_component_definition(component_type: ComponentType) -> Optional[ComponentDefinition]:
    """Get the component definition for a component type."""
    return COMPONENT_REGISTRY.get(component_type)


def get_required_parameters(component_type: ComponentType) -> List[str]:
    """Get the required parameters for a component type."""
    definition = COMPONENT_REGISTRY.get(component_type)
    if definition is None:
        return []
    return list(definition.required_parameters)


def get_optional_parameters(component_type: ComponentType) -> List[str]:
    """Get the optional parameters for a component type."""
    definition = COMPONENT_REGISTRY.get(component_type)
    if definition is None:
        return []
    return list(definition.optional_parameters)


def get_feature_parameters(component_type: ComponentType) -> List[str]:
    """Get the feature parameters for a component type."""
    definition = COMPONENT_REGISTRY.get(component_type)
    if definition is None:
        return []
    return list(definition.feature_parameters)


def is_supported_component(component_type: ComponentType) -> bool:
    """Check if a component type is supported."""
    return component_type in COMPONENT_REGISTRY


def resolve_component_type(name: str) -> Optional[ComponentType]:
    """Resolve a component name (possibly a synonym) to a ComponentType."""
    key = name.strip().lower()
    return COMPONENT_SYNONYMS.get(key)


def list_supported_components() -> List[ComponentType]:
    """List all supported component types."""
    return list(COMPONENT_REGISTRY.keys())


# ---------------------------------------------------------------------------
# Feature-level parameter requirements
# ---------------------------------------------------------------------------

FEATURE_REGISTRY: Dict[str, ComponentDefinition] = {
    # Hole feature requirements
    "hole": ComponentDefinition(
        component_type=ComponentType.HOLLOW_CYLINDER,  # reuse type field
        display_name="Hole",
        required_parameters=["hole_diameter", "hole_position"],
        optional_parameters=["hole_depth"],
        feature_parameters=[],
        description="A circular hole feature.",
    ),
    # Slot feature requirements
    "slot": ComponentDefinition(
        component_type=ComponentType.RECTANGULAR_PLATE,
        display_name="Slot",
        required_parameters=["slot_length", "slot_width", "slot_position"],
        optional_parameters=["slot_depth"],
        feature_parameters=[],
        description="A rectangular slot feature.",
    ),
    # Fillet feature requirements
    "fillet": ComponentDefinition(
        component_type=ComponentType.BOX,
        display_name="Fillet",
        required_parameters=["fillet_radius"],
        optional_parameters=[],
        feature_parameters=[],
        description="A fillet edge rounding.",
    ),
    # Chamfer feature requirements
    "chamfer": ComponentDefinition(
        component_type=ComponentType.BOX,
        display_name="Chamfer",
        required_parameters=["chamfer_size"],
        optional_parameters=[],
        feature_parameters=[],
        description="A chamfer edge bevel.",
    ),
    # Hole pattern requirements
    "pattern": ComponentDefinition(
        component_type=ComponentType.PLATE_WITH_HOLES,
        display_name="Hole Pattern",
        required_parameters=[
            "hole_diameter",
            "hole_count",
            "pattern_arrangement",
            "pattern_spacing_or_radius",
            "pattern_position_or_reference",
        ],
        optional_parameters=[],
        feature_parameters=[],
        description="A patterned hole arrangement.",
    ),
}


def get_feature_definition(feature_type: str) -> Optional[ComponentDefinition]:
    """Get the feature parameter definition for a feature type."""
    return FEATURE_REGISTRY.get(feature_type)


def is_supported_feature(feature_type: str) -> bool:
    """Check if a feature type is supported."""
    return feature_type in FEATURE_REGISTRY


def get_required_feature_parameters(feature_type: str) -> List[str]:
    """Get the required parameters for a feature type."""
    definition = FEATURE_REGISTRY.get(feature_type)
    if definition is None:
        return []
    return list(definition.required_parameters)


def get_optional_feature_parameters(feature_type: str) -> List[str]:
    """Get the optional parameters for a feature type."""
    definition = FEATURE_REGISTRY.get(feature_type)
    if definition is None:
        return []
    return list(definition.optional_parameters)
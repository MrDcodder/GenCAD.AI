"""
Component registry for the structured JSON generation module.

Defines the supported mechanical component library with canonical names,
aliases, required/optional parameters, and engineering constraints.

This registry is used by the JSON generator to standardise component
definitions rather than relying on hardcoded component-specific conditions.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass
class ComponentDefinition:
    """Definition of a supported component type."""
    component_type: str
    display_name: str
    aliases: List[str] = field(default_factory=list)
    required_parameters: List[str] = field(default_factory=list)
    optional_parameters: List[str] = field(default_factory=list)
    feature_parameters: List[str] = field(default_factory=list)
    description: str = ""
    engineering_constraints: List[str] = field(default_factory=list)
    cad_template: Optional[str] = None

    def all_parameters(self) -> List[str]:
        """Return all known parameters for this component."""
        return self.required_parameters + self.optional_parameters + self.feature_parameters

    def is_required(self, param_name: str) -> bool:
        """Check if a parameter is required for this component."""
        return param_name in self.required_parameters


# ---------------------------------------------------------------------------
# Component parameter definitions
# ---------------------------------------------------------------------------

COMPONENT_REGISTRY: Dict[str, ComponentDefinition] = {
    "box": ComponentDefinition(
        component_type="box",
        display_name="Rectangular Box",
        aliases=["rectangular box", "cuboid", "rectangular block"],
        required_parameters=["length", "width", "height"],
        optional_parameters=["material", "tolerance"],
        description="A solid rectangular box (cuboid).",
        cad_template="box_template",
    ),
    "cylinder": ComponentDefinition(
        component_type="cylinder",
        display_name="Solid Cylinder",
        aliases=["solid cylinder", "cylindrical rod", "round bar"],
        required_parameters=["diameter", "height"],
        optional_parameters=["material", "tolerance"],
        description="A solid cylindrical shaft/rod.",
        cad_template="cylinder_template",
    ),
    "hollow_cylinder": ComponentDefinition(
        component_type="hollow_cylinder",
        display_name="Hollow Cylinder",
        aliases=["tube", "sleeve", "spacer", "bush", "bushing", "hollow shaft"],
        required_parameters=["outer_diameter", "inner_diameter", "height"],
        optional_parameters=["material", "tolerance"],
        description="A hollow cylindrical tube/sleeve.",
        engineering_constraints=["inner_diameter < outer_diameter", "inner_diameter > 0"],
        cad_template="hollow_cylinder_template",
    ),
    "cone": ComponentDefinition(
        component_type="cone",
        display_name="Cone",
        aliases=["conical", "frustum"],
        required_parameters=["base_diameter", "height"],
        optional_parameters=["top_diameter", "material", "tolerance"],
        description="A cone or frustum.",
        cad_template="cone_template",
    ),
    "sphere": ComponentDefinition(
        component_type="sphere",
        display_name="Sphere",
        aliases=["ball", "spherical"],
        required_parameters=["diameter"],
        optional_parameters=["material", "tolerance"],
        description="A solid sphere.",
        cad_template="sphere_template",
    ),
    "rectangular_plate": ComponentDefinition(
        component_type="rectangular_plate",
        display_name="Rectangular Plate",
        aliases=["plate", "flat plate"],
        required_parameters=["length", "width", "thickness"],
        optional_parameters=["material", "tolerance"],
        description="A flat rectangular plate.",
        cad_template="plate_template",
    ),
    "shaft": ComponentDefinition(
        component_type="shaft",
        display_name="Shaft",
        aliases=["axle", "spindle"],
        required_parameters=["diameter", "length"],
        optional_parameters=["material", "tolerance"],
        description="A cylindrical shaft.",
        cad_template="shaft_template",
    ),
    "disc": ComponentDefinition(
        component_type="disc",
        display_name="Disc",
        aliases=["disk", "circular plate"],
        required_parameters=["diameter", "thickness"],
        optional_parameters=["material", "tolerance"],
        description="A flat circular disc.",
        cad_template="disc_template",
    ),
    "prism": ComponentDefinition(
        component_type="prism",
        display_name="Prism",
        aliases=[],
        required_parameters=["base_type", "base_dimension", "height"],
        optional_parameters=["material", "tolerance"],
        description="A prism with a polygonal base.",
        cad_template="prism_template",
    ),
    "plate_with_holes": ComponentDefinition(
        component_type="plate_with_holes",
        display_name="Plate with Holes",
        aliases=["perforated plate", "mounting plate"],
        required_parameters=["length", "width", "thickness", "hole_count", "hole_diameter"],
        optional_parameters=["hole_positions", "material", "tolerance"],
        feature_parameters=["holes"],
        description="A rectangular plate with holes.",
        engineering_constraints=["hole_diameter <= min(length, width)"],
        cad_template="plate_with_holes_template",
    ),
    "cylinder_with_holes": ComponentDefinition(
        component_type="cylinder_with_holes",
        display_name="Cylinder with Holes",
        aliases=[],
        required_parameters=["diameter", "height", "hole_count", "hole_diameter"],
        optional_parameters=["hole_positions", "material", "tolerance"],
        feature_parameters=["holes"],
        description="A cylinder with holes.",
        cad_template="cylinder_with_holes_template",
    ),
    "shaft_with_steps": ComponentDefinition(
        component_type="shaft_with_steps",
        display_name="Stepped Shaft",
        aliases=["stepped shaft"],
        required_parameters=["sections"],
        optional_parameters=["material", "tolerance"],
        feature_parameters=["steps"],
        description="A shaft with multiple diameter sections.",
        cad_template="shaft_with_steps_template",
    ),
    "block_with_pockets": ComponentDefinition(
        component_type="block_with_pockets",
        display_name="Block with Pockets",
        aliases=[],
        required_parameters=["length", "width", "thickness", "pocket_count"],
        optional_parameters=["pocket_dimensions", "pocket_positions", "material", "tolerance"],
        feature_parameters=["pockets"],
        description="A rectangular block with pockets.",
        cad_template="block_with_pockets_template",
    ),
    "mounting_plate": ComponentDefinition(
        component_type="mounting_plate",
        display_name="Mounting Plate",
        aliases=[],
        required_parameters=["length", "width", "thickness", "hole_count", "hole_diameter"],
        optional_parameters=["hole_positions", "material", "tolerance"],
        feature_parameters=["holes"],
        description="A mounting plate with bolt holes.",
        cad_template="mounting_plate_template",
    ),
    "simple_mounting_bracket": ComponentDefinition(
        component_type="simple_mounting_bracket",
        display_name="Simple Mounting Bracket",
        aliases=["l-bracket", "angle bracket", "mounting bracket"],
        required_parameters=["length", "width", "thickness", "leg_width", "hole_count", "hole_diameter"],
        optional_parameters=["hole_positions", "material", "tolerance"],
        feature_parameters=["holes"],
        description="An L-shaped mounting bracket.",
        cad_template="simple_mounting_bracket_template",
    ),
}


# ---------------------------------------------------------------------------
# Alias lookup: alias -> canonical component_type
# ---------------------------------------------------------------------------

ALIAS_TO_COMPONENT: Dict[str, str] = {}
for comp_type, definition in COMPONENT_REGISTRY.items():
    ALIAS_TO_COMPONENT[comp_type] = comp_type
    for alias in definition.aliases:
        ALIAS_TO_COMPONENT[alias.lower()] = comp_type


def get_component_definition(component_type: str) -> Optional[ComponentDefinition]:
    """Get the component definition for a component type."""
    return COMPONENT_REGISTRY.get(component_type)


def get_required_parameters(component_type: str) -> List[str]:
    """Get the required parameters for a component type."""
    definition = COMPONENT_REGISTRY.get(component_type)
    if definition is None:
        return []
    return list(definition.required_parameters)


def is_supported_component(component_type: str) -> bool:
    """Check if a component type is supported."""
    return component_type in COMPONENT_REGISTRY


def resolve_component_type(name: str) -> Optional[str]:
    """Resolve a component name (possibly an alias) to a canonical component_type."""
    key = name.strip().lower()
    return ALIAS_TO_COMPONENT.get(key)


def list_supported_components() -> List[str]:
    """List all supported component type names."""
    return list(COMPONENT_REGISTRY.keys())


def get_component_aliases(component_type: str) -> List[str]:
    """Get the aliases for a component type."""
    definition = COMPONENT_REGISTRY.get(component_type)
    if definition is None:
        return []
    return list(definition.aliases)

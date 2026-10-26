#!/usr/bin/env python3
"""
STEP Macro Generator
Generates FreeCAD Python macros that produce STEP files from natural language prompts.
Single purpose: prompt -> parameters -> FreeCAD macro -> STEP file.
"""

import re
import json
from dataclasses import dataclass
from typing import Dict, Any, List, Optional


@dataclass
class ExtractedParams:
    """Parameters extracted from prompt."""
    part_type: str = "plate"
    width: float = 100.0
    height: float = 80.0
    thickness: float = 10.0
    diameter: float = 20.0
    length: float = 100.0
    hole_diameter: float = 5.0
    hole_positions: List[List[float]] = None
    hole_count_x: int = 2
    hole_count_y: int = 2
    hole_spacing: float = 30.0
    hole_pattern: str = "grid"
    fillet_radius: float = 0.0
    chamfer_distance: float = 0.0
    output_name: str = "part"

    def __post_init__(self):
        if self.hole_positions is None:
            self.hole_positions = []


class ParameterExtractor:
    """Extract CAD parameters from natural language prompt."""
    
    # Regex patterns for dimensions - matches WxH or WxHxT
    DIM_PATTERN = re.compile(r'(\d+(?:\.\d+)?)\s*(?:mm)?\s*[xX×]\s*(\d+(?:\.\d+)?)\s*(?:mm)?(?:\s*[xX×]\s*(\d+(?:\.\d+)?)\s*(?:mm)?)?', re.IGNORECASE)
    DIA_PATTERN = re.compile(r'(?:diameter|dia|ø|Ø)\s*[:=]?\s*(\d+(?:\.\d+)?)', re.IGNORECASE)
    HOLE_DIA_PATTERN = re.compile(r'(?:hole|drill)\s*(?:diameter|dia|ø|Ø)?\s*[:=]?\s*(\d+(?:\.\d+)?)', re.IGNORECASE)
    THICK_PATTERN = re.compile(r'(?:thickness|thick)\s*[:=]?\s*(\d+(?:\.\d+)?)', re.IGNORECASE)
    LENGTH_PATTERN = re.compile(r'(?:length|long)\s*[:=]?\s*(\d+(?:\.\d+)?)', re.IGNORECASE)
    FILLET_PATTERN = re.compile(r'fillet\s*(?:radius)?\s*[:=]?\s*(\d+(?:\.\d+)?)', re.IGNORECASE)
    CHAMFER_PATTERN = re.compile(r'chamfer\s*(?:distance)?\s*[:=]?\s*(\d+(?:\.\d+)?)', re.IGNORECASE)
    COUNT_PATTERN = re.compile(r'(\d+)\s*(?:holes?|x|by)\s*(\d+)', re.IGNORECASE)
    SPACING_PATTERN = re.compile(r'spacing\s*[:=]?\s*(\d+(?:\.\d+)?)', re.IGNORECASE)
    
    def extract(self, prompt: str) -> ExtractedParams:
        params = ExtractedParams()
        prompt_lower = prompt.lower()
        
        # Detect part type - ORDER MATTERS: specific first
        if any(kw in prompt_lower for kw in ["shaft", "cylinder", "rod", "pin", "axle"]):
            params.part_type = "shaft"
        elif any(kw in prompt_lower for kw in ["bracket", "mount", "flange", "l-bracket", "l bracket"]):
            params.part_type = "bracket"
        elif any(kw in prompt_lower for kw in ["hole pattern", "hole grid", "hole array", "bolt pattern", "bolt circle", "grid of holes", "array of holes"]):
            params.part_type = "hole_pattern"
        else:
            params.part_type = "plate"
        
        # Extract dimensions: WxH or WxHxT
        dim_match = self.DIM_PATTERN.search(prompt)
        if dim_match:
            params.width = float(dim_match.group(1))
            params.height = float(dim_match.group(2))
            if dim_match.group(3):
                params.thickness = float(dim_match.group(3))
        
        # Diameter (for shafts/holes)
        dia_match = self.DIA_PATTERN.search(prompt)
        if dia_match:
            params.diameter = float(dia_match.group(1))
        
        hole_dia_match = self.HOLE_DIA_PATTERN.search(prompt)
        if hole_dia_match:
            params.hole_diameter = float(hole_dia_match.group(1))
        
        thick_match = self.THICK_PATTERN.search(prompt)
        if thick_match:
            params.thickness = float(thick_match.group(1))
        
        length_match = self.LENGTH_PATTERN.search(prompt)
        if length_match:
            params.length = float(length_match.group(1))
        
        fillet_match = self.FILLET_PATTERN.search(prompt)
        if fillet_match:
            params.fillet_radius = float(fillet_match.group(1))
        
        chamfer_match = self.CHAMFER_PATTERN.search(prompt)
        if chamfer_match:
            params.chamfer_distance = float(chamfer_match.group(1))
        
        # Keyway detection (store in a separate attr, not width)
        if "keyway" in prompt_lower:
            params.width = 1  # Flag for keyway
        
        # Hole pattern - check for "N hole" or "N holes" first
        hole_count_match = re.search(r'(\d+)\s*holes?', prompt_lower)
        if hole_count_match:
            params.hole_count_x = int(hole_count_match.group(1))
            params.hole_count_y = 1
        
        count_match = self.COUNT_PATTERN.search(prompt)
        if count_match:
            params.hole_count_x = int(count_match.group(1))
            params.hole_count_y = int(count_match.group(2))
        
        spacing_match = self.SPACING_PATTERN.search(prompt)
        if spacing_match:
            params.hole_spacing = float(spacing_match.group(1))
        
        if "circle" in prompt_lower or "circular" in prompt_lower or "bolt circle" in prompt_lower:
            params.hole_pattern = "circle"
        
        # Generate output name
        params.output_name = f"{params.part_type}_{int(params.width)}x{int(params.height)}"
        if params.part_type == "shaft":
            params.output_name = f"shaft_d{int(params.diameter)}_l{int(params.length)}"
        elif params.part_type == "hole_pattern":
            params.output_name = f"hole_pattern_{params.hole_pattern}_{params.hole_count_x}x{params.hole_count_y}"
        
        return params


class StepMacroGenerator:
    """Generates FreeCAD Python macros that export STEP files."""
    
    def generate(self, prompt: str) -> str:
        extractor = ParameterExtractor()
        params = extractor.extract(prompt)
        
        if params.part_type == "plate":
            return self._gen_plate_macro(params, prompt)
        elif params.part_type == "bracket":
            return self._gen_bracket_macro(params, prompt)
        elif params.part_type == "shaft":
            return self._gen_shaft_macro(params, prompt)
        elif params.part_type == "hole_pattern":
            return self._gen_hole_pattern_macro(params, prompt)
        else:
            return self._gen_plate_macro(params, prompt)
    
    def _gen_plate_macro(self, p: ExtractedParams, prompt: str) -> str:
        half_w, half_h = p.width / 2, p.height / 2
        
        # Generate hole positions for plate with holes
        hole_positions = []
        if "hole" in prompt.lower() and p.part_type == "plate":
            # Default to 4 corners
            margin = min(p.width, p.height) * 0.15
            hole_positions = [
                [-half_w + margin, -half_h + margin],
                [half_w - margin, -half_h + margin],
                [-half_w + margin, half_h - margin],
                [half_w - margin, half_h - margin],
            ]
        
        hole_code = ""
        if hole_positions:
            hole_code = f"""
# Hole sketch
hole_sketch = doc.addObject('Sketcher::SketchObject', 'HoleSketch')
hole_sketch.Support = (body, ['XY_Plane'])
hole_sketch.MapMode = 'FlatFace'
"""
            for pos in hole_positions:
                x, y = pos[0], pos[1]
                hole_code += f"hole_sketch.addGeometry(Part.Circle(App.Vector({x}, {y}, 0), App.Vector(0,0,1), {p.hole_diameter/2}))\n"
            hole_code += f"""
doc.recompute()
hole_feat = body.newObject('PartDesign::Hole', 'Holes')
hole_feat.Base = hole_sketch
hole_feat.Diameter = {p.hole_diameter}
hole_feat.Type = 0  # Through all
doc.recompute()
"""
        
        fillet_code = ""
        if p.fillet_radius > 0:
            fillet_code = f"""
# Fillet edges
fillet = body.newObject('PartDesign::Fillet', 'Fillet')
fillet.Radius = {p.fillet_radius}
# Note: Edge selection would need specific edge indices
doc.recompute()
"""
        
        chamfer_code = ""
        if p.chamfer_distance > 0:
            chamfer_code = f"""
# Chamfer edges
chamfer = body.newObject('PartDesign::Chamfer', 'Chamfer')
chamfer.Distance = {p.chamfer_distance}
doc.recompute()
"""
        
        return f'''# FreeCAD Macro: {p.output_name}
# Generated from: "{prompt}"
# Run in FreeCAD: Macro -> Execute -> this file
# Output: {p.output_name}.step

import FreeCAD as App
import Part
import Sketcher
import Import

doc = App.newDocument("{p.output_name}")
App.setActiveDocument("{p.output_name}")

# Create body
body = doc.addObject('PartDesign::Body', 'Body')

# Base sketch
sketch = doc.addObject('Sketcher::SketchObject', 'BaseSketch')
sketch.Support = (body, ['XY_Plane'])
sketch.MapMode = 'FlatFace'

# Rectangle centered at origin
sketch.addGeometry(Part.LineSegment(App.Vector({-half_w}, {-half_h}, 0), App.Vector({half_w}, {-half_h}, 0)))
sketch.addGeometry(Part.LineSegment(App.Vector({half_w}, {-half_h}, 0), App.Vector({half_w}, {half_h}, 0)))
sketch.addGeometry(Part.LineSegment(App.Vector({half_w}, {half_h}, 0), App.Vector({-half_w}, {half_h}, 0)))
sketch.addGeometry(Part.LineSegment(App.Vector({-half_w}, {half_h}, 0), App.Vector({-half_w}, {-half_h}, 0)))

# Constraints
sketch.addConstraint(Sketcher.Constraint('Coincident', 0, 2, 1, 1))
sketch.addConstraint(Sketcher.Constraint('Coincident', 1, 2, 2, 1))
sketch.addConstraint(Sketcher.Constraint('Coincident', 2, 2, 3, 1))
sketch.addConstraint(Sketcher.Constraint('Coincident', 3, 2, 0, 1))
sketch.addConstraint(Sketcher.Constraint('Horizontal', 0))
sketch.addConstraint(Sketcher.Constraint('Horizontal', 2))
sketch.addConstraint(Sketcher.Constraint('Vertical', 1))
sketch.addConstraint(Sketcher.Constraint('Vertical', 3))
sketch.addConstraint(Sketcher.Constraint('DistanceX', 0, 1, {p.width}))
sketch.addConstraint(Sketcher.Constraint('DistanceY', 1, 2, {p.height}))

doc.recompute()

# Pad (extrude)
pad = body.newObject('PartDesign::Pad', 'Pad')
pad.Base = sketch
pad.Length = {p.thickness}
pad.Type = 0

doc.recompute()

{hole_code}

{fillet_code}

{chamfer_code}

# Export STEP
import Part
shape = body.Shape
Part.export([body], "{p.output_name}.step")
print(f"STEP file saved: {p.output_name}.step")

# Save FCStd for reference
doc.saveAs("{p.output_name}.FCStd")
App.closeDocument("{p.output_name}")
'''

    def _gen_bracket_macro(self, p: ExtractedParams, prompt: str) -> str:
        t = p.thickness
        w = p.width
        h = p.height
        hole_d = p.hole_diameter
        
        return f'''# FreeCAD Macro: {p.output_name}
# Generated from: "{prompt}"
# Run in FreeCAD: Macro -> Execute -> this file
# Output: {p.output_name}.step

import FreeCAD as App
import Part
import Sketcher
import Import

doc = App.newDocument("{p.output_name}")
App.setActiveDocument("{p.output_name}")

body = doc.addObject('PartDesign::Body', 'Body')

# L-bracket sketch
sketch = doc.addObject('Sketcher::SketchObject', 'BaseSketch')
sketch.Support = (body, ['XY_Plane'])
sketch.MapMode = 'FlatFace'

# L-shape profile points
pts = [
    (0, 0), (w, 0), (w, t), (t, t), (t, h), (0, h)
]
for i in range(len(pts)):
    x1, y1 = pts[i]
    x2, y2 = pts[(i+1) % len(pts)]
    sketch.addGeometry(Part.LineSegment(App.Vector(x1, y1, 0), App.Vector(x2, y2, 0)))

# Closure constraints
for i in range(len(pts)):
    sketch.addConstraint(Sketcher.Constraint('Coincident', i, 2, (i+1)%len(pts), 1))
sketch.addConstraint(Sketcher.Constraint('Horizontal', 0))
sketch.addConstraint(Sketcher.Constraint('Vertical', 1))
sketch.addConstraint(Sketcher.Constraint('DistanceX', 0, 1, {w}))
sketch.addConstraint(Sketcher.Constraint('DistanceY', 1, 2, {t}))
sketch.addConstraint(Sketcher.Constraint('DistanceX', 2, 3, {w-t}))
sketch.addConstraint(Sketcher.Constraint('DistanceY', 3, 4, {h-t}))

doc.recompute()

# Extrude
pad = body.newObject('PartDesign::Pad', 'Pad')
pad.Base = sketch
pad.Length = {t}

doc.recompute()

# Mounting holes (4 corners)
hole_sketch = doc.addObject('Sketcher::SketchObject', 'HoleSketch')
hole_sketch.Support = (body, ['XY_Plane'])
hole_sketch.MapMode = 'FlatFace'
margin = {hole_d * 2}
hole_sketch.addGeometry(Part.Circle(App.Vector(margin, margin, 0), App.Vector(0,0,1), {hole_d/2}))
hole_sketch.addGeometry(Part.Circle(App.Vector(w-margin, margin, 0), App.Vector(0,0,1), {hole_d/2}))
hole_sketch.addGeometry(Part.Circle(App.Vector(margin, h-margin, 0), App.Vector(0,0,1), {hole_d/2}))
hole_sketch.addGeometry(Part.Circle(App.Vector(w-margin, h-margin, 0), App.Vector(0,0,1), {hole_d/2}))

doc.recompute()

hole_feat = body.newObject('PartDesign::Hole', 'MountingHoles')
hole_feat.Base = hole_sketch
hole_feat.Diameter = {hole_d}
hole_feat.Type = 0

doc.recompute()

# Export STEP
Part.export([body], "{p.output_name}.step")
print(f"STEP file saved: {p.output_name}.step")
doc.saveAs("{p.output_name}.FCStd")
App.closeDocument("{p.output_name}")
'''

    def _gen_shaft_macro(self, p: ExtractedParams, prompt: str) -> str:
        keyway_code = ""
        if "keyway" in prompt.lower():
            kw_w = p.diameter / 10
            kw_d = p.diameter / 8
            keyway_code = f'''
# Keyway cut
keyway_sketch = doc.addObject('Sketcher::SketchObject', 'KeywaySketch')
keyway_sketch.Support = (cylinder, ['XY_Plane'])
keyway_sketch.MapMode = 'FlatFace'
keyway_sketch.addGeometry(Part.LineSegment(App.Vector(-{kw_w/2}, -{p.diameter/2}, 0), App.Vector(-{kw_w/2}, -{p.diameter/2 - kw_d}, 0)))
keyway_sketch.addGeometry(Part.LineSegment(App.Vector(-{kw_w/2}, -{p.diameter/2 - kw_d}, 0), App.Vector({kw_w/2}, -{p.diameter/2 - kw_d}, 0)))
keyway_sketch.addGeometry(Part.LineSegment(App.Vector({kw_w/2}, -{p.diameter/2 - kw_d}, 0), App.Vector({kw_w/2}, -{p.diameter/2}, 0)))
keyway_sketch.addGeometry(Part.LineSegment(App.Vector({kw_w/2}, -{p.diameter/2}, 0), App.Vector(-{kw_w/2}, -{p.diameter/2}, 0)))
doc.recompute()

cut = doc.addObject('PartDesign::Pocket', 'Keyway')
cut.Base = keyway_sketch
cut.Length = {p.length}
cut.Type = 0
doc.recompute()'''
        
        return f'''# FreeCAD Macro: {p.output_name}
# Generated from: "{prompt}"
# Run in FreeCAD: Macro -> Execute -> this file
# Output: {p.output_name}.step

import FreeCAD as App
import Part
import Import

doc = App.newDocument("{p.output_name}")
App.setActiveDocument("{p.output_name}")

# Create cylinder (Part workbench - no sketch needed)
cylinder = doc.addObject('Part::Cylinder', 'Shaft')
cylinder.Radius = {p.diameter}/2
cylinder.Height = {p.length}
cylinder.Angle = 360

doc.recompute()

{keyway_code}

# Export STEP
Part.export([cylinder], "{p.output_name}.step")
print(f"STEP file saved: {p.output_name}.step")
doc.saveAs("{p.output_name}.FCStd")
App.closeDocument("{p.output_name}")
'''

    def _gen_hole_pattern_macro(self, p: ExtractedParams, prompt: str) -> str:
        r = p.hole_diameter / 2
        
        if p.hole_pattern == "circle":
            hole_code = ""
            # Circle centered at (0,0) with radius based on plate size
            circle_radius = min(p.width, p.height) / 3
            for i in range(p.hole_count_x):
                angle = 2 * 3.14159 * i / p.hole_count_x
                x = circle_radius * __import__('math').cos(angle)
                y = circle_radius * __import__('math').sin(angle)
                hole_code += f"hole_sketch.addGeometry(Part.Circle(App.Vector({x:.2f}, {y:.2f}, 0), App.Vector(0,0,1), {r}))\n"
        else:
            hole_code = ""
            # Grid centered on plate
            start_x = -p.width/2 + p.hole_spacing
            start_y = -p.height/2 + p.hole_spacing
            for i in range(p.hole_count_x):
                for j in range(p.hole_count_y):
                    x = start_x + i * p.hole_spacing
                    y = start_y + j * p.hole_spacing
                    hole_code += f"hole_sketch.addGeometry(Part.Circle(App.Vector({x}, {y}, 0), App.Vector(0,0,1), {r}))\n"
        
        return f'''# FreeCAD Macro: {p.output_name}
# Generated from: "{prompt}"
# Run in FreeCAD: Macro -> Execute -> this file
# Output: {p.output_name}.step

import FreeCAD as App
import Part
import Sketcher
import Import

doc = App.newDocument("{p.output_name}")
App.setActiveDocument("{p.output_name}")

body = doc.addObject('PartDesign::Body', 'Body')

# Base plate 100x100x10
sketch = doc.addObject('Sketcher::SketchObject', 'BaseSketch')
sketch.Support = (body, ['XY_Plane'])
sketch.MapMode = 'FlatFace'
sketch.addGeometry(Part.LineSegment(App.Vector(-50,-50,0), App.Vector(50,-50,0)))
sketch.addGeometry(Part.LineSegment(App.Vector(50,-50,0), App.Vector(50,50,0)))
sketch.addGeometry(Part.LineSegment(App.Vector(50,50,0), App.Vector(-50,50,0)))
sketch.addGeometry(Part.LineSegment(App.Vector(-50,50,0), App.Vector(-50,-50,0)))
doc.recompute()

pad = body.newObject('PartDesign::Pad', 'BasePlate')
pad.Base = sketch
pad.Length = 10
doc.recompute()

# Hole pattern
hole_sketch = doc.addObject('Sketcher::SketchObject', 'HolePatternSketch')
hole_sketch.Support = (body, ['XY_Plane'])
hole_sketch.MapMode = 'FlatFace'

{hole_code}
doc.recompute()

hole_feat = body.newObject('PartDesign::Hole', 'Holes')
hole_feat.Base = hole_sketch
hole_feat.Diameter = {p.hole_diameter}
hole_feat.Type = 0

doc.recompute()

# Export STEP
Part.export([body], "{p.output_name}.step")
print(f"STEP file saved: {p.output_name}.step")
doc.saveAs("{p.output_name}.FCStd")
App.closeDocument("{p.output_name}")
'''


def main():
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python step_macro_generator.py \"<prompt>\"")
        print()
        print("Examples:")
        print('  python step_macro_generator.py "100x80x6 plate with 4 holes"')
        print('  python step_macro_generator.py "L bracket 60x80x8"')
        print('  python step_macro_generator.py "shaft diameter 20 length 100"')
        print('  python step_macro_generator.py "3x3 hole grid spacing 25"')
        print('  python step_macro_generator.py "50x50x10 plate fillet 2 chamfer 1"')
        sys.exit(1)
    
    prompt = " ".join(sys.argv[1:])
    generator = StepMacroGenerator()
    macro_code = generator.generate(prompt)
    
    # Save macro file
    extractor = ParameterExtractor()
    params = extractor.extract(prompt)
    filename = f"{params.output_name}_macro.py"
    
    with open(filename, 'w') as f:
        f.write(macro_code)
    
    print(f"Generated: {filename}")
    print(f"Run in FreeCAD: Macro -> Execute -> {filename}")
    print(f"Produces: {params.output_name}.step")
    print()
    print("--- Macro preview (first 50 lines) ---")
    for line in macro_code.split('\n')[:50]:
        print(line)


if __name__ == "__main__":
    main()
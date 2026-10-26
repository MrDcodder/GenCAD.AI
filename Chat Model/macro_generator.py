#!/usr/bin/env python3
"""
Self-contained CAD Macro Generator
Generates macro scripts for various CAD software from natural language prompts.
No external APIs, no CAD engine - pure code generation.
"""

import json
import sys
from typing import Dict, List, Optional
from dataclasses import dataclass
from abc import ABC, abstractmethod


@dataclass
class MacroRequest:
    prompt: str
    software: str
    parameters: Dict[str, any]


class CADMacroGenerator(ABC):
    """Abstract base for CAD macro generators."""
    
    @property
    @abstractmethod
    def software_name(self) -> str:
        pass
    
    @property
    @abstractmethod
    def file_extension(self) -> str:
        pass
    
    @abstractmethod
    def generate(self, request: MacroRequest) -> str:
        pass


class FreeCADMacroGenerator(CADMacroGenerator):
    """Generates FreeCAD Python macros."""
    
    @property
    def software_name(self) -> str:
        return "FreeCAD"
    
    @property
    def file_extension(self) -> str:
        return ".FCMacro"
    
    def generate(self, request: MacroRequest) -> str:
        prompt = request.prompt.lower()
        
        # Template-based generation for common operations
        if any(kw in prompt for kw in ["plate", "block", "box", "cube", "rectangular"]):
            return self._generate_plate(request)
        elif any(kw in prompt for kw in ["bracket", "mount", "flange"]):
            return self._generate_bracket(request)
        elif any(kw in prompt for kw in ["hole", "drill", "bolt hole"]):
            return self._generate_hole_pattern(request)
        elif any(kw in prompt for kw in ["shaft", "cylinder", "round"]):
            return self._generate_shaft(request)
        else:
            return self._generate_generic(request)
    
    def _generate_plate(self, req: MacroRequest) -> str:
        params = req.parameters
        width = params.get("width", 100)
        height = params.get("height", 80)
        thickness = params.get("thickness", 10)
        holes = params.get("holes", [])
        
        hole_code = ""
        if holes:
            hole_code = f"""
# Create hole sketch
hole_sketch = doc.addObject('Sketcher::SketchObject', 'HoleSketch')
hole_sketch.Support = (body, ['XY_Plane'])
hole_sketch.MapMode = 'FlatFace'
"""
            for i, h in enumerate(holes):
                x, y, d = h.get("x", 0), h.get("y", 0), h.get("diameter", 5)
                hole_code += f"hole_sketch.addGeometry(Part.Circle(App.Vector({x}, {y}, 0), App.Vector(0,0,1), {d/2}))\n"
            hole_code += f"""
doc.recompute()
hole = body.newObject('PartDesign::Hole', 'Holes')
hole.Base = hole_sketch
hole.Diameter = {holes[0].get("diameter", 5) if holes else 5}
"""
        
        return f'''# FreeCAD Macro: Plate {width}x{height}x{thickness}
# Generated from prompt: "{req.prompt}"

import FreeCAD as App
import FreeCADGui as Gui
import Part
import Sketcher

doc = App.newDocument("Plate")
App.setActiveDocument("Plate")

# Create body
body = doc.addObject('PartDesign::Body', 'Body')

# Create base sketch
sketch = doc.addObject('Sketcher::SketchObject', 'BaseSketch')
sketch.Support = (body, ['XY_Plane'])
sketch.MapMode = 'FlatFace'

# Rectangle centered at origin
half_w, half_h = {width}/2, {height}/2
sketch.addGeometry(Part.LineSegment(App.Vector(-half_w, -half_h, 0), App.Vector(half_w, -half_h, 0)))
sketch.addGeometry(Part.LineSegment(App.Vector(half_w, -half_h, 0), App.Vector(half_w, half_h, 0)))
sketch.addGeometry(Part.LineSegment(App.Vector(half_w, half_h, 0), App.Vector(-half_w, half_h, 0)))
sketch.addGeometry(Part.LineSegment(App.Vector(-half_w, half_h, 0), App.Vector(-half_w, -half_h, 0)))

# Constraints
sketch.addConstraint(Sketcher.Constraint('Coincident', 0, 2, 1, 1))
sketch.addConstraint(Sketcher.Constraint('Coincident', 1, 2, 2, 1))
sketch.addConstraint(Sketcher.Constraint('Coincident', 2, 2, 3, 1))
sketch.addConstraint(Sketcher.Constraint('Coincident', 3, 2, 0, 1))
sketch.addConstraint(Sketcher.Constraint('Horizontal', 0))
sketch.addConstraint(Sketcher.Constraint('Horizontal', 2))
sketch.addConstraint(Sketcher.Constraint('Vertical', 1))
sketch.addConstraint(Sketcher.Constraint('Vertical', 3))
sketch.addConstraint(Sketcher.Constraint('DistanceX', 0, 1, {width}))
sketch.addConstraint(Sketcher.Constraint('DistanceY', 1, 2, {height}))

doc.recompute()

# Pad (extrude)
pad = body.newObject('PartDesign::Pad', 'Pad')
pad.Base = sketch
pad.Length = {thickness}
pad.Type = 0  # Length

doc.recompute()

{hole_code}

# Save
doc.saveAs("plate_{width}x{height}x{thickness}.FCStd")
print("Plate created successfully")
App.closeDocument("Plate")
'''

    def _generate_bracket(self, req: MacroRequest) -> str:
        params = req.parameters
        width = params.get("width", 60)
        height = params.get("height", 80)
        thickness = params.get("thickness", 8)
        hole_d = params.get("hole_diameter", 6)
        
        return f'''# FreeCAD Macro: L-Bracket {width}x{height}x{thickness}
# Generated from prompt: "{req.prompt}"

import FreeCAD as App
import Part
import Sketcher

doc = App.newDocument("Bracket")
App.setActiveDocument("Bracket")

body = doc.addObject('PartDesign::Body', 'Body')

# Base plate sketch
sketch = doc.addObject('Sketcher::SketchObject', 'BaseSketch')
sketch.Support = (body, ['XY_Plane'])
sketch.MapMode = 'FlatFace'

# L-shape profile
t = {thickness}
w = {width}
h = {height}

# Outer profile
pts = [
    (0, 0), (w, 0), (w, t), (t, t), (t, h), (0, h)
]
for i in range(len(pts)):
    x1, y1 = pts[i]
    x2, y2 = pts[(i+1)%len(pts)]
    sketch.addGeometry(Part.LineSegment(App.Vector(x1, y1, 0), App.Vector(x2, y2, 0)))

# Constraints for closure
for i in range(len(pts)):
    sketch.addConstraint(Sketcher.Constraint('Coincident', i, 2, (i+1)%len(pts), 1))
sketch.addConstraint(Sketcher.Constraint('Horizontal', 0))
sketch.addConstraint(Sketcher.Constraint('Vertical', 1))
sketch.addConstraint(Sketcher.Constraint('DistanceX', 0, 1, w))
sketch.addConstraint(Sketcher.Constraint('DistanceY', 1, 2, t))
sketch.addConstraint(Sketcher.Constraint('DistanceX', 2, 3, w-t))
sketch.addConstraint(Sketcher.Constraint('DistanceY', 3, 4, h-t))

doc.recompute()

# Pad
pad = body.newObject('PartDesign::Pad', 'Pad')
pad.Base = sketch
pad.Length = {thickness}

doc.recompute()

# Mounting holes
hole_sketch = doc.addObject('Sketcher::SketchObject', 'HoleSketch')
hole_sketch.Support = (body, ['XY_Plane'])
hole_sketch.MapMode = 'FlatFace'

hole_sketch.addGeometry(Part.Circle(App.Vector({hole_d*2}, {hole_d*2}, 0), App.Vector(0,0,1), {hole_d/2}))
hole_sketch.addGeometry(Part.Circle(App.Vector(w-{hole_d*2}, {hole_d*2}, 0), App.Vector(0,0,1), {hole_d/2}))
hole_sketch.addGeometry(Part.Circle(App.Vector({hole_d*2}, h-{hole_d*2}, 0), App.Vector(0,0,1), {hole_d/2}))
hole_sketch.addGeometry(Part.Circle(App.Vector(w-{hole_d*2}, h-{hole_d*2}, 0), App.Vector(0,0,1), {hole_d/2}))

doc.recompute()

hole = body.newObject('PartDesign::Hole', 'MountingHoles')
hole.Base = hole_sketch
hole.Diameter = {hole_d}
hole.Type = 0  # Through all

doc.recompute()
doc.saveAs("bracket_{width}x{height}x{thickness}.FCStd")
print("Bracket created successfully")
App.closeDocument("Bracket")
'''

    def _generate_hole_pattern(self, req: MacroRequest) -> str:
        params = req.parameters
        pattern = params.get("pattern", "grid")
        count_x = params.get("count_x", 2)
        count_y = params.get("count_y", 2)
        spacing = params.get("spacing", 30)
        diameter = params.get("diameter", 5)
        
        if pattern == "grid":
            hole_code = ""
            for i in range(count_x):
                for j in range(count_y):
                    x = 20 + i * spacing
                    y = 20 + j * spacing
                    hole_code += f"hole_sketch.addGeometry(Part.Circle(App.Vector({x}, {y}, 0), App.Vector(0,0,1), {diameter/2}))\n"
        else:  # circle
            hole_code = "import math\n"
            for i in range(count_x):
                angle = 2 * 3.14159 * i / count_x
                x = 50 + 30 * __import__('math').cos(angle)
                y = 50 + 30 * __import__('math').sin(angle)
                hole_code += f"hole_sketch.addGeometry(Part.Circle(App.Vector({x:.2f}, {y:.2f}, 0), App.Vector(0,0,1), {diameter/2}))\n"
        
        return f'''# FreeCAD Macro: Hole Pattern ({pattern})
# Generated from prompt: "{req.prompt}"

import FreeCAD as App
import Part
import Sketcher

doc = App.newDocument("HolePattern")
App.setActiveDocument("HolePattern")

body = doc.addObject('PartDesign::Body', 'Body')

# Base plate (100x100x10)
sketch = doc.addObject('Sketcher::SketchObject', 'BaseSketch')
sketch.Support = (body, ['XY_Plane'])
sketch.MapMode = 'FlatFace'
sketch.addGeometry(Part.LineSegment(App.Vector(0,0,0), App.Vector(100,0,0)))
sketch.addGeometry(Part.LineSegment(App.Vector(100,0,0), App.Vector(100,100,0)))
sketch.addGeometry(Part.LineSegment(App.Vector(100,100,0), App.Vector(0,100,0)))
sketch.addGeometry(Part.LineSegment(App.Vector(0,100,0), App.Vector(0,0,0)))
doc.recompute()

pad = body.newObject('PartDesign::Pad', 'BasePlate')
pad.Base = sketch
pad.Length = 10
doc.recompute()

# Hole pattern sketch
hole_sketch = doc.addObject('Sketcher::SketchObject', 'HolePatternSketch')
hole_sketch.Support = (body, ['XY_Plane'])
hole_sketch.MapMode = 'FlatFace'

{hole_code}
doc.recompute()

hole = body.newObject('PartDesign::Hole', 'Holes')
hole.Base = hole_sketch
hole.Diameter = {diameter}
hole.Type = 0

doc.recompute()
doc.saveAs("hole_pattern_{pattern}.FCStd")
print("Hole pattern created")
App.closeDocument("HolePattern")
'''

    def _generate_shaft(self, req: MacroRequest) -> str:
        params = req.parameters
        diameter = params.get("diameter", 20)
        length = params.get("length", 100)
        keyway = params.get("keyway", False)
        
        keyway_code = ""
        if keyway:
            kw_w = diameter / 10
            kw_d = diameter / 8
            keyway_code = f'''
# Keyway cut
keyway_sketch = doc.addObject('Sketcher::SketchObject', 'KeywaySketch')
keyway_sketch.Support = (cylinder, ['XY_Plane'])
keyway_sketch.MapMode = 'FlatFace'
keyway_sketch.addGeometry(Part.LineSegment(App.Vector(-{kw_w/2}, -{diameter/2}, 0), App.Vector(-{kw_w/2}, -{diameter/2 - kw_d}, 0)))
keyway_sketch.addGeometry(Part.LineSegment(App.Vector(-{kw_w/2}, -{diameter/2 - kw_d}, 0), App.Vector({kw_w/2}, -{diameter/2 - kw_d}, 0)))
keyway_sketch.addGeometry(Part.LineSegment(App.Vector({kw_w/2}, -{diameter/2 - kw_d}, 0), App.Vector({kw_w/2}, -{diameter/2}, 0)))
keyway_sketch.addGeometry(Part.LineSegment(App.Vector({kw_w/2}, -{diameter/2}, 0), App.Vector(-{kw_w/2}, -{diameter/2}, 0)))
doc.recompute()

cut = doc.addObject('PartDesign::Pocket', 'Keyway')
cut.Base = keyway_sketch
cut.Length = {length}
cut.Type = 0
doc.recompute()'''
        
        return f'''# FreeCAD Macro: Shaft D{diameter} x L{length}
# Generated from prompt: "{req.prompt}"

import FreeCAD as App
import Part

doc = App.newDocument("Shaft")
App.setActiveDocument("Shaft")

# Create cylinder directly (no sketch needed for simple revolution)
cylinder = doc.addObject('Part::Cylinder', 'Shaft')
cylinder.Radius = {diameter}/2
cylinder.Height = {length}
cylinder.Angle = 360

doc.recompute()

{keyway_code}

doc.saveAs("shaft_d{diameter}_l{length}.FCStd")
print("Shaft created")
App.closeDocument("Shaft")
'''

    def _generate_generic(self, req: MacroRequest) -> str:
        return f'''# FreeCAD Macro: Custom Part
# Generated from prompt: "{req.prompt}"
# Parameters: {json.dumps(req.parameters, indent=2)}

import FreeCAD as App
import Part
import Sketcher

doc = App.newDocument("CustomPart")
App.setActiveDocument("CustomPart")

body = doc.addObject('PartDesign::Body', 'Body')

# TODO: Implement based on specific requirements
# This is a template - extend with your geometry

print("Custom part template created")
doc.saveAs("custom_part.FCStd")
App.closeDocument("CustomPart")
'''


class SolidWorksMacroGenerator(CADMacroGenerator):
    """Generates SolidWorks VBA macros."""
    
    @property
    def software_name(self) -> str:
        return "SolidWorks"
    
    @property
    def file_extension(self) -> str:
        return ".swp"
    
    def generate(self, request: MacroRequest) -> str:
        return f'''Option Explicit

' SolidWorks Macro: {request.prompt}
' Generated from prompt

Dim swApp As SldWorks.SldWorks
Dim swModel As SldWorks.ModelDoc2
Dim swPart As SldWorks.PartDoc
Dim swSketch As SldWorks.Sketch
Dim swFeat As SldWorks.Feature
Dim boolstatus As Boolean
Dim vSkLines As Variant

Sub main()
    Set swApp = Application.SldWorks
    Set swModel = swApp.NewDocument("C:\\ProgramData\\SOLIDWORKS\\SOLIDWORKS 2024\\templates\\Part.prtdot", 0, 0, 0)
    Set swPart = swModel
    
    ' TODO: Implement from prompt: {request.prompt}
    ' Parameters: {json.dumps(request.parameters)}
    
    swModel.SaveAs3 "custom_part.sldprt", 0, 0
    swApp.CloseDoc "custom_part"
End Sub
'''


class AutoCADMacroGenerator(CADMacroGenerator):
    """Generates AutoCAD AutoLISP/Script files."""
    
    @property
    def software_name(self) -> str:
        return "AutoCAD"
    
    @property
    def file_extension(self) -> str:
        return ".scr"
    
    def generate(self, request: MacroRequest) -> str:
        return f'''; AutoCAD Script: {request.prompt}
; Generated from prompt
; Parameters: {json.dumps(request.parameters)}

; TODO: Implement from prompt
; Example commands:
; _box 0,0,0 100,80,10
; _circle 50,50,0 25
; _extrude _last "" 10

; Save
_saveas custom_part.dwg
_quit
'''


class Fusion360MacroGenerator(CADMacroGenerator):
    """Generates Fusion 360 Python scripts."""
    
    @property
    def software_name(self) -> str:
        return "Fusion 360"
    
    @property
    def file_extension(self) -> str:
        return ".py"
    
    def generate(self, request: MacroRequest) -> str:
        return f'''# Fusion 360 Script: {request.prompt}
# Generated from prompt
# Parameters: {json.dumps(request.parameters)}

import adsk.core, adsk.fusion, traceback

def run(context):
    ui = None
    try:
        app = adsk.core.Application.get()
        ui = app.userInterface
        design = adsk.fusion.Design.cast(app.activeProduct)
        
        # TODO: Implement from prompt
        # Example: Create sketch, extrude, etc.
        
        ui.messageBox('Script completed')
    except:
        if ui:
            ui.messageBox('Failed:\\n' + traceback.format_exc())
'''


class MacroGenerator:
    """Main macro generator - routes to appropriate CAD generator."""
    
    def __init__(self):
        self.generators: Dict[str, CADMacroGenerator] = {
            "freecad": FreeCADMacroGenerator(),
            "solidworks": SolidWorksMacroGenerator(),
            "autocad": AutoCADMacroGenerator(),
            "fusion360": Fusion360MacroGenerator(),
        }
    
    def list_software(self) -> List[str]:
        return list(self.generators.keys())
    
    def get_generator(self, software: str) -> Optional[CADMacroGenerator]:
        return self.generators.get(software.lower())
    
    def generate(self, prompt: str, software: str, parameters: Dict = None) -> str:
        generator = self.get_generator(software)
        if not generator:
            raise ValueError(f"Unknown software: {software}. Available: {self.list_software()}")
        
        request = MacroRequest(
            prompt=prompt,
            software=software,
            parameters=parameters or {}
        )
        return generator.generate(request)
    
    def interactive(self):
        """Interactive mode - asks for software and prompt."""
        print("=" * 60)
        print("CAD MACRO GENERATOR")
        print("=" * 60)
        print("\nSupported CAD software:")
        for i, sw in enumerate(self.list_software(), 1):
            gen = self.generators[sw]
            print(f"  {i}. {gen.software_name} ({gen.file_extension})")
        
        # Get software choice
        while True:
            try:
                choice = input(f"\nSelect software (1-{len(self.generators)}): ").strip()
                idx = int(choice) - 1
                if 0 <= idx < len(self.generators):
                    software = self.list_software()[idx]
                    break
                print("Invalid choice. Try again.")
            except (ValueError, EOFError, KeyboardInterrupt):
                print("\nCancelled.")
                return
        
        generator = self.generators[software]
        print(f"\nSelected: {generator.software_name}")
        print(f"Output format: {generator.file_extension}")
        
        # Get prompt
        print("\nEnter your design prompt (e.g., '100x80x10 plate with 4 M5 holes at corners'):")
        prompt = input("> ").strip()
        if not prompt:
            print("Empty prompt. Cancelled.")
            return
        
        # Get optional parameters
        params = {}
        print("\nOptional parameters (press Enter for defaults):")
        for key in ["width", "height", "thickness", "diameter", "hole_diameter", "length", "count_x", "count_y", "spacing", "pattern"]:
            val = input(f"  {key}: ").strip()
            if val:
                try:
                    params[key] = float(val) if '.' in val else int(val)
                except ValueError:
                    params[key] = val
        
        # Generate
        print(f"\nGenerating {generator.software_name} macro...")
        try:
            code = self.generate(prompt, software, params)
            filename = f"macro_{software}{generator.file_extension}"
            with open(filename, 'w') as f:
                f.write(code)
            print(f"✓ Macro saved to: {filename}")
            print("\n--- Generated Code ---")
            print(code[:2000] + ("..." if len(code) > 2000 else ""))
        except Exception as e:
            print(f"✗ Error: {e}")


def main():
    generator = MacroGenerator()
    
    if len(sys.argv) == 1:
        # Interactive mode
        generator.interactive()
    elif len(sys.argv) >= 3:
        # CLI mode: python macro_generator.py <software> "<prompt>" [key=val ...]
        software = sys.argv[1]
        prompt = sys.argv[2]
        params = {}
        for arg in sys.argv[3:]:
            if '=' in arg:
                k, v = arg.split('=', 1)
                try:
                    params[k] = float(v) if '.' in v else int(v)
                except ValueError:
                    params[k] = v
        
        try:
            code = generator.generate(prompt, software, params)
            gen = generator.get_generator(software)
            filename = f"macro_{software}{gen.file_extension}"
            with open(filename, 'w') as f:
                f.write(code)
            print(f"Generated: {filename}")
        except Exception as e:
            print(f"Error: {e}")
            sys.exit(1)
    else:
        print("Usage:")
        print("  python macro_generator.py                          # Interactive mode")
        print("  python macro_generator.py freecad \"100x50 plate\"  # CLI mode")
        print("  python macro_generator.py solidworks \"bracket\" width=60 height=80")


if __name__ == "__main__":
    main()
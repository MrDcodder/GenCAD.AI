# FreeCAD Macro: shaft_d25_l150
# Generated from: "shaft diameter 25 length 150 with keyway"
# Run in FreeCAD: Macro -> Execute -> this file
# Output: shaft_d25_l150.step

import FreeCAD as App
import Part
import Import

doc = App.newDocument("shaft_d25_l150")
App.setActiveDocument("shaft_d25_l150")

# Create cylinder (Part workbench - no sketch needed)
cylinder = doc.addObject('Part::Cylinder', 'Shaft')
cylinder.Radius = 25.0/2
cylinder.Height = 150.0
cylinder.Angle = 360

doc.recompute()


# Keyway cut
keyway_sketch = doc.addObject('Sketcher::SketchObject', 'KeywaySketch')
keyway_sketch.Support = (cylinder, ['XY_Plane'])
keyway_sketch.MapMode = 'FlatFace'
keyway_sketch.addGeometry(Part.LineSegment(App.Vector(-1.25, -12.5, 0), App.Vector(-1.25, -9.375, 0)))
keyway_sketch.addGeometry(Part.LineSegment(App.Vector(-1.25, -9.375, 0), App.Vector(1.25, -9.375, 0)))
keyway_sketch.addGeometry(Part.LineSegment(App.Vector(1.25, -9.375, 0), App.Vector(1.25, -12.5, 0)))
keyway_sketch.addGeometry(Part.LineSegment(App.Vector(1.25, -12.5, 0), App.Vector(-1.25, -12.5, 0)))
doc.recompute()

cut = doc.addObject('PartDesign::Pocket', 'Keyway')
cut.Base = keyway_sketch
cut.Length = 150.0
cut.Type = 0
doc.recompute()

# Export STEP
Part.export([cylinder], "shaft_d25_l150.step")
print(f"STEP file saved: shaft_d25_l150.step")
doc.saveAs("shaft_d25_l150.FCStd")
App.closeDocument("shaft_d25_l150")

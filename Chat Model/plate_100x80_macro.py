# FreeCAD Macro: plate_100x80
# Generated from: "100x80x6 plate with 4 M5 holes"
# Run in FreeCAD: Macro -> Execute -> this file
# Output: plate_100x80.step

import FreeCAD as App
import Part
import Sketcher
import Import

doc = App.newDocument("plate_100x80")
App.setActiveDocument("plate_100x80")

# Create body
body = doc.addObject('PartDesign::Body', 'Body')

# Base sketch
sketch = doc.addObject('Sketcher::SketchObject', 'BaseSketch')
sketch.Support = (body, ['XY_Plane'])
sketch.MapMode = 'FlatFace'

# Rectangle centered at origin
sketch.addGeometry(Part.LineSegment(App.Vector(-50.0, -40.0, 0), App.Vector(50.0, -40.0, 0)))
sketch.addGeometry(Part.LineSegment(App.Vector(50.0, -40.0, 0), App.Vector(50.0, 40.0, 0)))
sketch.addGeometry(Part.LineSegment(App.Vector(50.0, 40.0, 0), App.Vector(-50.0, 40.0, 0)))
sketch.addGeometry(Part.LineSegment(App.Vector(-50.0, 40.0, 0), App.Vector(-50.0, -40.0, 0)))

# Constraints
sketch.addConstraint(Sketcher.Constraint('Coincident', 0, 2, 1, 1))
sketch.addConstraint(Sketcher.Constraint('Coincident', 1, 2, 2, 1))
sketch.addConstraint(Sketcher.Constraint('Coincident', 2, 2, 3, 1))
sketch.addConstraint(Sketcher.Constraint('Coincident', 3, 2, 0, 1))
sketch.addConstraint(Sketcher.Constraint('Horizontal', 0))
sketch.addConstraint(Sketcher.Constraint('Horizontal', 2))
sketch.addConstraint(Sketcher.Constraint('Vertical', 1))
sketch.addConstraint(Sketcher.Constraint('Vertical', 3))
sketch.addConstraint(Sketcher.Constraint('DistanceX', 0, 1, 100.0))
sketch.addConstraint(Sketcher.Constraint('DistanceY', 1, 2, 80.0))

doc.recompute()

# Pad (extrude)
pad = body.newObject('PartDesign::Pad', 'Pad')
pad.Base = sketch
pad.Length = 6.0
pad.Type = 0

doc.recompute()


# Hole sketch
hole_sketch = doc.addObject('Sketcher::SketchObject', 'HoleSketch')
hole_sketch.Support = (body, ['XY_Plane'])
hole_sketch.MapMode = 'FlatFace'
hole_sketch.addGeometry(Part.Circle(App.Vector(-38.0, -28.0, 0), App.Vector(0,0,1), 2.5))
hole_sketch.addGeometry(Part.Circle(App.Vector(38.0, -28.0, 0), App.Vector(0,0,1), 2.5))
hole_sketch.addGeometry(Part.Circle(App.Vector(-38.0, 28.0, 0), App.Vector(0,0,1), 2.5))
hole_sketch.addGeometry(Part.Circle(App.Vector(38.0, 28.0, 0), App.Vector(0,0,1), 2.5))

doc.recompute()
hole_feat = body.newObject('PartDesign::Hole', 'Holes')
hole_feat.Base = hole_sketch
hole_feat.Diameter = 5.0
hole_feat.Type = 0  # Through all
doc.recompute()






# Export STEP
import Part
shape = body.Shape
Part.export([body], "plate_100x80.step")
print(f"STEP file saved: plate_100x80.step")

# Save FCStd for reference
doc.saveAs("plate_100x80.FCStd")
App.closeDocument("plate_100x80")

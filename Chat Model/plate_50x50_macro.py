# FreeCAD Macro: plate_50x50
# Generated from: "50x50x10 plate fillet 2 chamfer 1"
# Run in FreeCAD: Macro -> Execute -> this file
# Output: plate_50x50.step

import FreeCAD as App
import Part
import Sketcher
import Import

doc = App.newDocument("plate_50x50")
App.setActiveDocument("plate_50x50")

# Create body
body = doc.addObject('PartDesign::Body', 'Body')

# Base sketch
sketch = doc.addObject('Sketcher::SketchObject', 'BaseSketch')
sketch.Support = (body, ['XY_Plane'])
sketch.MapMode = 'FlatFace'

# Rectangle centered at origin
sketch.addGeometry(Part.LineSegment(App.Vector(-25.0, -25.0, 0), App.Vector(25.0, -25.0, 0)))
sketch.addGeometry(Part.LineSegment(App.Vector(25.0, -25.0, 0), App.Vector(25.0, 25.0, 0)))
sketch.addGeometry(Part.LineSegment(App.Vector(25.0, 25.0, 0), App.Vector(-25.0, 25.0, 0)))
sketch.addGeometry(Part.LineSegment(App.Vector(-25.0, 25.0, 0), App.Vector(-25.0, -25.0, 0)))

# Constraints
sketch.addConstraint(Sketcher.Constraint('Coincident', 0, 2, 1, 1))
sketch.addConstraint(Sketcher.Constraint('Coincident', 1, 2, 2, 1))
sketch.addConstraint(Sketcher.Constraint('Coincident', 2, 2, 3, 1))
sketch.addConstraint(Sketcher.Constraint('Coincident', 3, 2, 0, 1))
sketch.addConstraint(Sketcher.Constraint('Horizontal', 0))
sketch.addConstraint(Sketcher.Constraint('Horizontal', 2))
sketch.addConstraint(Sketcher.Constraint('Vertical', 1))
sketch.addConstraint(Sketcher.Constraint('Vertical', 3))
sketch.addConstraint(Sketcher.Constraint('DistanceX', 0, 1, 50.0))
sketch.addConstraint(Sketcher.Constraint('DistanceY', 1, 2, 50.0))

doc.recompute()

# Pad (extrude)
pad = body.newObject('PartDesign::Pad', 'Pad')
pad.Base = sketch
pad.Length = 10.0
pad.Type = 0

doc.recompute()




# Fillet edges
fillet = body.newObject('PartDesign::Fillet', 'Fillet')
fillet.Radius = 2.0
# Note: Edge selection would need specific edge indices
doc.recompute()



# Chamfer edges
chamfer = body.newObject('PartDesign::Chamfer', 'Chamfer')
chamfer.Distance = 1.0
doc.recompute()


# Export STEP
import Part
shape = body.Shape
Part.export([body], "plate_50x50.step")
print(f"STEP file saved: plate_50x50.step")

# Save FCStd for reference
doc.saveAs("plate_50x50.FCStd")
App.closeDocument("plate_50x50")

# FreeCAD Macro: bracket_60x80
# Generated from: "L bracket 60x80x8"
# Run in FreeCAD: Macro -> Execute -> this file
# Output: bracket_60x80.step

import FreeCAD as App
import Part
import Sketcher
import Import

doc = App.newDocument("bracket_60x80")
App.setActiveDocument("bracket_60x80")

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
sketch.addConstraint(Sketcher.Constraint('DistanceX', 0, 1, 60.0))
sketch.addConstraint(Sketcher.Constraint('DistanceY', 1, 2, 8.0))
sketch.addConstraint(Sketcher.Constraint('DistanceX', 2, 3, 52.0))
sketch.addConstraint(Sketcher.Constraint('DistanceY', 3, 4, 72.0))

doc.recompute()

# Extrude
pad = body.newObject('PartDesign::Pad', 'Pad')
pad.Base = sketch
pad.Length = 8.0

doc.recompute()

# Mounting holes (4 corners)
hole_sketch = doc.addObject('Sketcher::SketchObject', 'HoleSketch')
hole_sketch.Support = (body, ['XY_Plane'])
hole_sketch.MapMode = 'FlatFace'
margin = 10.0
hole_sketch.addGeometry(Part.Circle(App.Vector(margin, margin, 0), App.Vector(0,0,1), 2.5))
hole_sketch.addGeometry(Part.Circle(App.Vector(w-margin, margin, 0), App.Vector(0,0,1), 2.5))
hole_sketch.addGeometry(Part.Circle(App.Vector(margin, h-margin, 0), App.Vector(0,0,1), 2.5))
hole_sketch.addGeometry(Part.Circle(App.Vector(w-margin, h-margin, 0), App.Vector(0,0,1), 2.5))

doc.recompute()

hole_feat = body.newObject('PartDesign::Hole', 'MountingHoles')
hole_feat.Base = hole_sketch
hole_feat.Diameter = 5.0
hole_feat.Type = 0

doc.recompute()

# Export STEP
Part.export([body], "bracket_60x80.step")
print(f"STEP file saved: bracket_60x80.step")
doc.saveAs("bracket_60x80.FCStd")
App.closeDocument("bracket_60x80")

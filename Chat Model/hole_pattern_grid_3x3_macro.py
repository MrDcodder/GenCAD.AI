# FreeCAD Macro: hole_pattern_grid_3x3
# Generated from: "3x3 hole grid spacing 25"
# Run in FreeCAD: Macro -> Execute -> this file
# Output: hole_pattern_grid_3x3.step

import FreeCAD as App
import Part
import Sketcher
import Import

doc = App.newDocument("hole_pattern_grid_3x3")
App.setActiveDocument("hole_pattern_grid_3x3")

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

hole_sketch.addGeometry(Part.Circle(App.Vector(-25.0, -25.0, 0), App.Vector(0,0,1), 2.5))
hole_sketch.addGeometry(Part.Circle(App.Vector(-25.0, 0.0, 0), App.Vector(0,0,1), 2.5))
hole_sketch.addGeometry(Part.Circle(App.Vector(-25.0, 25.0, 0), App.Vector(0,0,1), 2.5))
hole_sketch.addGeometry(Part.Circle(App.Vector(0.0, -25.0, 0), App.Vector(0,0,1), 2.5))
hole_sketch.addGeometry(Part.Circle(App.Vector(0.0, 0.0, 0), App.Vector(0,0,1), 2.5))
hole_sketch.addGeometry(Part.Circle(App.Vector(0.0, 25.0, 0), App.Vector(0,0,1), 2.5))
hole_sketch.addGeometry(Part.Circle(App.Vector(25.0, -25.0, 0), App.Vector(0,0,1), 2.5))
hole_sketch.addGeometry(Part.Circle(App.Vector(25.0, 0.0, 0), App.Vector(0,0,1), 2.5))
hole_sketch.addGeometry(Part.Circle(App.Vector(25.0, 25.0, 0), App.Vector(0,0,1), 2.5))

doc.recompute()

hole_feat = body.newObject('PartDesign::Hole', 'Holes')
hole_feat.Base = hole_sketch
hole_feat.Diameter = 5.0
hole_feat.Type = 0

doc.recompute()

# Export STEP
Part.export([body], "hole_pattern_grid_3x3.step")
print(f"STEP file saved: hole_pattern_grid_3x3.step")
doc.saveAs("hole_pattern_grid_3x3.FCStd")
App.closeDocument("hole_pattern_grid_3x3")

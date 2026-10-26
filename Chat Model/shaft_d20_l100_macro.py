# FreeCAD Macro: shaft_d20_l100
# Generated from: "shaft diameter 20 length 100"
# Run in FreeCAD: Macro -> Execute -> this file
# Output: shaft_d20_l100.step

import FreeCAD as App
import Part
import Import

doc = App.newDocument("shaft_d20_l100")
App.setActiveDocument("shaft_d20_l100")

# Create cylinder (Part workbench - no sketch needed)
cylinder = doc.addObject('Part::Cylinder', 'Shaft')
cylinder.Radius = 20.0/2
cylinder.Height = 100.0
cylinder.Angle = 360

doc.recompute()



# Export STEP
Part.export([cylinder], "shaft_d20_l100.step")
print(f"STEP file saved: shaft_d20_l100.step")
doc.saveAs("shaft_d20_l100.FCStd")
App.closeDocument("shaft_d20_l100")

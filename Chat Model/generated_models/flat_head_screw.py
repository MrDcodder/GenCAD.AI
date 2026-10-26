
import FreeCAD, Part, Mesh

doc = FreeCAD.newDocument("flat_head_screw")

head_diameter = 12.0
head_height = 3.0
shaft_diameter = 4.0
shaft_length = 22.0

head = Part.makeCylinder(head_diameter / 2.0, head_height)
shaft = Part.makeCylinder(shaft_diameter / 2.0, shaft_length)
shaft.Placement.Base = FreeCAD.Vector(0, 0, head_height)
part = head.fuse(shaft)

slot_w = 1.6
slot_l = 4.5
slot_depth = 2.4
slot1 = Part.makeBox(slot_w, head_diameter, slot_depth, FreeCAD.Vector(-slot_w / 2.0, -head_diameter / 2.0, 0.0))
slot2 = Part.makeBox(head_diameter, slot_w, slot_depth, FreeCAD.Vector(-head_diameter / 2.0, -slot_w / 2.0, 0.0))
part = part.cut(slot1)
part = part.cut(slot2)

obj = doc.addObject("Part::Feature", "GeneratedScrew")
obj.Shape = part
doc.recompute()

out_path = r"C:\Users\Gamer\Documents\project\GenCAD\Chat Model\generated_models\flat_head_screw.stl"
Mesh.export([obj], out_path)
print(out_path)

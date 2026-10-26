import FreeCAD, Part, Mesh

doc = FreeCAD.newDocument('test_screw')
head = Part.makeCylinder(6.0, 3.0)
shaft = Part.makeCylinder(2.0, 20.0)
shaft.Placement.Base = FreeCAD.Vector(0, 0, 3.0)
part = head.fuse(shaft)
obj = doc.addObject('Part::Feature', 'GeneratedScrew')
obj.Shape = part
doc.recompute()
out = r'C:\Users\Gamer\Documents\project\GenCAD\Chat Model\generated_models\test_screw.stl'
Mesh.export([obj], out)
print(out)

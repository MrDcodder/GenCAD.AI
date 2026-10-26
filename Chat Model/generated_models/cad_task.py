
import FreeCAD, Part, Mesh

doc = FreeCAD.newDocument("cad_task")
plate = Part.makeBox(60.0, 60.0, 3.0)
obj = doc.addObject("Part::Feature", "GeneratedPlate")
obj.Shape = plate
doc.recompute()

out_path = r"C:\Users\Gamer\Documents\project\GenCAD\Chat Model\generated_models\cad_task.stl"
Mesh.export([obj], out_path)
print(out_path)

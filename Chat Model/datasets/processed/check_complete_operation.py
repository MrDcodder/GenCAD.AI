import glob
import os
import sys

import FreeCAD

model_dir = r"C:\Users\Gamer\Documents\project\Chat Model\datasets\processed\user_query_models\models"
files = sorted(glob.glob(os.path.join(model_dir, "*.FCStd")))
print(f"fcstd_total {len(files)}")
bad = []
for path in files:
    try:
        doc = FreeCAD.open(path)
        object_count = len(doc.Objects)
        shape_count = sum(1 for obj in doc.Objects if hasattr(obj, 'Shape'))
        print(os.path.basename(path), "objects=", object_count, "shapes=", shape_count)
    except Exception as e:
        bad.append((os.path.basename(path), str(e)))
        print("ERROR", os.path.basename(path), e)
print("bad_count", len(bad))
print("first_bad", bad[:3])

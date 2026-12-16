from pathlib import Path
import bpy
import runpy
from mathutils import Vector

driver = runpy.run_path(
    str(Path(__file__).resolve().parents[2] / "kae/backends/blender/driver.py")
)
bpy.ops.wm.read_factory_settings(use_empty=True)
parent = bpy.data.objects.new("parent", None)
bpy.context.scene.collection.objects.link(parent)
parent.location = (1, 2, 3)
parent.scale = (1, 2, 3)
for shape in ["sphere", "cylinder", "box"]:
    driver["build_part"](
        parent,
        dict(
            id=shape,
            primitive=shape,
            position=[1, 1, 1],
            size=[1.0, 1.5, 2],
            color=[0.3, 0.5, 0.7],
        ),
    )
    bpy.context.view_layer.update()
    obj = bpy.context.object
    coords = [obj.matrix_world @ v.co for v in obj.data.vertices]
    extents = [max(a) - min(a) for a in zip(*coords)]
    center = [(max(a) + min(a)) / 2 for a in zip(*coords)]
    assert (Vector(extents) - Vector((1, 3, 6))).length < 0.00001
    assert (Vector(center) - Vector((2, 4, 6))).length < 0.00001
    print(shape, extents, center)

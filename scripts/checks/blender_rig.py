"""Exercise parenting and pose reset inside Blender, without rendering."""

from pathlib import Path
import runpy

import bpy
from mathutils import Vector

driver = runpy.run_path(
    str(Path(__file__).resolve().parents[2] / "kae/backends/blender/driver.py")
)
bpy.ops.wm.read_factory_settings(use_empty=True)
parent = bpy.data.objects.new("parent", None)
bpy.context.scene.collection.objects.link(parent)
parent.location = (1, 2, 3)
parent.scale = (2, 2, 2)
arm = driver["skeleton"](
    parent,
    {
        "arm": {"start": [0, 0, 2], "end": [0, 0, 1], "parent": None},
        "forearm": {"start": [0, 0, 1], "end": [0, 0, 0], "parent": "arm"},
    },
)


def make(name, position):
    data = dict(
        id=name,
        position=position,
        size=[0.2, 0.2, 0.2],
        primitive="sphere",
        color=[1, 1, 1],
    )
    obj = driver["build_part"](parent, data)
    driver["attach"](obj, arm, "forearm")
    return obj, data


hand, _ = make("hand", [0, 0, 0])
mouth, lip = make("mouth", [0, 0, 0.5])
lip["smile"] = True
lip["neutral"] = [v.co.copy() for v in mouth.data.vertices]
eye, lid = make("eye", [0, 0, 0.7])
lid["blink_origin"] = 0.7


def check(upper, lower, expected, expression):
    driver["pose"](
        arm,
        [(mouth, lip), (eye, lid)],
        dict(
            joints={"arm": [0, upper, 0], "forearm": [0, lower, 0]},
            smile=expression,
            blink=expression,
        ),
    )
    bpy.context.view_layer.update()
    assert (hand.matrix_world.translation - Vector(expected)).length < 1e-5
    assert abs(eye.scale.z - (1 - 0.97 * expression)) < 1e-5
    assert abs(mouth.scale.x - (1 + 0.24 * expression)) < 1e-5
    displacements = [
        v.co.z - base.z
        for v, base in zip(mouth.data.vertices, lip["neutral"], strict=True)
    ]
    assert abs(max(displacements) - 0.05 * expression) < 1e-5
    print("FK check:", upper, lower, expression, hand.matrix_world.translation)


check(0, 0, (1, 2, 3), 0)
check(-90, 0, (5, 2, 7), 1)
check(-90, 90, (3, 2, 5), 0.5)
check(0, 0, (1, 2, 3), 0)

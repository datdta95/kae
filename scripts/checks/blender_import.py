"""Offline format and skeletal motion probe, run in a disposable factory-startup Blender."""

from pathlib import Path
from tempfile import TemporaryDirectory
import json
from math import radians

import bpy
from mathutils import Vector


def fixture():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end = 1, 13
    scene.render.fps = 24
    bpy.ops.object.armature_add()
    arm = bpy.context.object
    bone = arm.pose.bones[0]
    bone.rotation_mode = "XYZ"
    for frame, angle in [(1, 0), (13, 45)]:
        bone.rotation_euler.x = radians(angle)
        bone.keyframe_insert(data_path="rotation_euler", frame=frame)
    bpy.ops.mesh.primitive_cube_add(size=0.4, location=(0, 0, 1))
    mesh = bpy.context.object
    mesh.parent = arm
    mesh.vertex_groups.new(name=bone.name).add(list(range(8)), 1.0, "REPLACE")
    mesh.modifiers.new("Skin", "ARMATURE").object = arm
    material = bpy.data.materials.new("Blue")
    material.use_nodes = True
    material.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (
        0.1,
        0.2,
        0.9,
        1,
    )
    mesh.data.materials.append(material)
    scene.frame_set(1)


def measure():
    (mesh,) = (obj for obj in bpy.context.scene.objects if obj.type == "MESH")
    (arm,) = (obj for obj in bpy.context.scene.objects if obj.type == "ARMATURE")
    assert any(m.type == "ARMATURE" and m.object == arm for m in mesh.modifiers)
    assert mesh.data.materials and mesh.vertex_groups and arm.animation_data.action
    centers = []
    for frame in (1, 7, 13):
        bpy.context.scene.frame_set(frame)
        ev = mesh.evaluated_get(bpy.context.evaluated_depsgraph_get())
        vertices = ev.data.vertices
        center = sum((ev.matrix_world @ v.co for v in vertices), Vector()) / len(
            vertices
        )
        centers.append([round(v, 5) for v in center])
    return dict(
        bones=len(arm.data.bones),
        centers=centers,
        vertices=len(mesh.data.vertices),
        actions=len(bpy.data.actions),
    )


with TemporaryDirectory() as folder:
    fixture()
    results = {"original": measure()}
    bpy.context.scene.frame_set(1)
    glb = str(Path(folder) / "probe.glb")
    fbx = str(Path(folder) / "probe.fbx")
    bpy.ops.export_scene.gltf(filepath=glb, export_format="GLB")
    bpy.ops.export_scene.fbx(
        filepath=fbx, add_leaf_bones=False, bake_anim_simplify_factor=0
    )
    for kind, path in (("glb", glb), ("fbx", fbx)):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        if kind == "glb":
            bpy.ops.import_scene.gltf(filepath=path, disable_bone_shape=True)
        else:
            bpy.ops.import_scene.fbx(filepath=path, anim_offset=1)
        results[kind] = measure()
    assert (
        Vector(results["original"]["centers"][0])
        - Vector(results["original"]["centers"][-1])
    ).length > 0.5
    print(json.dumps(results), flush=True)
    for kind in ("glb", "fbx"):
        assert results[kind]["bones"] == 1
        for a, b in zip(
            results["original"]["centers"], results[kind]["centers"], strict=True
        ):
            assert (Vector(a) - Vector(b)).length < 0.001, (kind, a, b)

    # Play a binary FBX, then transfer it to a GLB without any animation.
    # The changed joint name forces the explicit mapping path.
    from runpy import run_path
    from shutil import copyfile

    driver = run_path(
        str(Path(__file__).resolve().parents[2] / "kae/backends/blender/motion.py")
    )
    base = Path(folder)
    source = base / "source.fbx"
    copyfile(fbx, source)
    action = bpy.data.actions[0].name
    request = {"action": action, "frames": 13, "fps": 24, "loop": False, "mapping": {}}
    for transfer in (False, True):
        if transfer:
            source.rename(base / "donor.fbx")
            fixture()
            arm = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
            arm.animation_data_clear()
            arm.pose.bones[0].name = "Target"
            bpy.ops.export_scene.gltf(
                filepath=str(base / "source.glb"),
                export_format="GLB",
                export_animations=False,
            )
            request["mapping"] = {"Bone": "Target"}
        (base / "request.json").write_text(json.dumps(request))
        driver["main"](base)
        motion = json.loads((base / "motion.json").read_text())
        assert len(motion["frames"]) == 13
        for i, expected in zip((0, 6, 12), results["original"]["centers"], strict=True):
            vertices = motion["frames"][i]["Cube"]
            center = sum(map(Vector, vertices), Vector()) / len(vertices)
            assert (center - Vector(expected)).length < 0.001, (
                transfer,
                center,
                expected,
            )
        print("FBX motion passed", "mapped" if transfer else "native")

"""Run only inside Blender with a KAE-generated, data-only preview packet."""

from array import array
from base64 import b64decode
from hashlib import sha256
import json
import sys
from math import radians, atan2, hypot
from pathlib import Path
from runpy import run_path
from tempfile import NamedTemporaryFile

import bpy
from mathutils import Vector, Euler, Matrix


def aim(obj, target):
    obj.rotation_euler = (
        (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()
    )


def rgb(color):
    return tuple(
        c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in color
    )


def surface(part):
    mat = bpy.data.materials.new("Surface")
    mat.use_nodes = True
    inputs = mat.node_tree.nodes.get("Principled BSDF").inputs
    mat.diffuse_color = (*rgb(part["color"]), 1)
    inputs["Base Color"].default_value = mat.diffuse_color
    inputs["Roughness"].default_value = part.get("roughness", 0.5)
    inputs["Metallic"].default_value = part.get("metallic", 0)
    return mat


def build_part(parent, part):
    shape = part["primitive"]
    if shape == "mesh":
        mesh = bpy.data.meshes.new(part["name"])
        mesh.from_pydata(part["vertices"], [], part["faces"])
        for color in part["colors"]:
            mesh.materials.append(surface({"color": color}))
        for polygon, index, smooth in zip(
            mesh.polygons, part["materials"], part["smooth"], strict=True
        ):
            polygon.material_index = index
            polygon.use_smooth = smooth
        mesh.update()
        obj = bpy.data.objects.new(part["name"], mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.parent = parent
        return obj
    if shape == "sphere":
        bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=0.5)
    elif shape == "cylinder":
        bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=0.5, depth=1)
    elif shape == "box":
        bpy.ops.mesh.primitive_cube_add(size=1)
    else:
        raise ValueError("Unexpected primitive")
    obj = bpy.context.object
    obj.name = part["id"]
    # Every primitive starts with unit extents. Bake local size before parenting.
    obj.scale = part["size"]
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.parent = parent
    obj.location = part["position"]
    if shape == "sphere":
        for polygon in obj.data.polygons:
            polygon.use_smooth = True
    else:
        bevel = obj.modifiers.new("Rounded edges", "BEVEL")
        bevel.width = min(part["size"]) * 0.12
        bevel.segments = 4
        bevel.harden_normals = True
        obj.modifiers.new("Face normals", "WEIGHTED_NORMAL")
    obj.data.materials.append(surface(part))
    return obj


def skeleton(parent, bones):
    """Create a Blender armature with rigid joint-local rotations."""
    data = bpy.data.armatures.new("Rest")
    arm = bpy.data.objects.new("Skeleton", data)
    bpy.context.scene.collection.objects.link(arm)
    arm.parent = parent
    bpy.context.view_layer.objects.active = arm
    arm.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    try:
        for name, spec in bones.items():
            bone = data.edit_bones.new(name)
            bone.head = spec["start"]
            bone.tail = spec["end"]
            if spec["parent"]:
                bone.parent = data.edit_bones[spec["parent"]]
    finally:
        bpy.ops.object.mode_set(mode="OBJECT")
    return arm


def attach(obj, arm, name):
    bone = arm.data.bones[name]
    obj.parent = arm
    obj.parent_type = "BONE"
    obj.parent_bone = name
    # Blender uses the bone tail as the child origin.
    obj.matrix_parent_inverse = (
        bone.matrix_local @ Matrix.Translation((0, bone.length, 0))
    ).inverted()


def pose(arm, face, channels):
    for name, bone in arm.pose.bones.items():
        rest = bone.bone.matrix_local.to_3x3()
        rotation = Euler(
            tuple(map(radians, channels["joints"][name])), "XYZ"
        ).to_matrix()
        bone.rotation_quaternion = (rest.transposed() @ rotation @ rest).to_quaternion()
    for obj, part in face:
        if "blink_origin" in part:
            origin = part["blink_origin"]
            amount = 1 - 0.97 * channels["blink"]
            if part["id"].endswith("_iris"):
                obj.scale.x = 1 + channels["blink"] * 0.82
                obj.scale.z = max(0.13, amount)
            else:
                obj.scale.z = amount
            obj.location.z = origin + (part["position"][2] - origin) * amount
        elif part.get("smile"):
            # Bend the neutral ellipsoid upward at both corners in local space.
            smile = channels["smile"]
            opening = channels.get("mouth_open", 0)
            rounding = channels.get("mouth_round", 0)
            obj.scale.x = (1 + 0.24 * smile) * (1 - 0.52 * rounding)
            for vertex, base in zip(obj.data.vertices, part["neutral"], strict=True):
                vertex.co.z = (
                    base.z * (1 + 2.4 * opening)
                    - opening * part["size"][2] * 0.75
                    + smile
                    * part["size"][0]
                    * 0.25
                    * (2 * base.x / part["size"][0]) ** 2
                )
            obj.data.update()


def place(obj, transform):
    obj.location = transform["position"]
    obj.rotation_euler = tuple(map(radians, transform["rotation_deg"]))
    obj.scale = transform["scale"]


def interact(events, parents, rigs):
    """Evaluate hand sockets first, then aim heads at the updated world targets."""
    bpy.context.view_layer.update()
    for event in events:
        if event["kind"] == "look":
            continue
        arm = rigs[event["actor"]][0]
        bone = arm.pose.bones[event["kind"].replace("hand", "forearm")]
        parents[event["target"]].location = arm.matrix_world @ bone.tail + Vector(
            event["offset"]
        )
    bpy.context.view_layer.update()
    for event in events:
        if event["kind"] != "look":
            continue
        arm = rigs[event["actor"]][0]
        head = arm.pose.bones["head"]
        point = parents[event["target"]].matrix_world.translation + Vector(
            event["offset"]
        )
        local = arm.matrix_world.inverted() @ point - head.head
        torso = head.parent
        parent_rotation = (
            torso.matrix.to_3x3() @ torso.bone.matrix_local.to_3x3().transposed()
        )
        x, y, z = parent_rotation.transposed() @ local
        yaw = max(-0.85, min(0.85, atan2(x, -y)))
        pitch = max(-0.65, min(0.65, -atan2(z, hypot(x, y))))
        rest = head.bone.matrix_local.to_3x3()
        aimed = (
            rest.transposed() @ Euler((pitch, 0, yaw), "XYZ").to_matrix() @ rest
        ).to_quaternion()
        head.rotation_quaternion = head.rotation_quaternion.slerp(
            aimed, event["weight"]
        )


def configure_studio(scene, studio):
    display = scene.display
    shading = display.shading
    display.render_aa = "5"
    shading.light = "STUDIO"
    shading.studio_light = "paint.sl"
    shading.color_type = "MATERIAL"
    shading.show_cavity = True
    shading.cavity_type = "WORLD"
    shading.cavity_valley_factor = 1.35
    display.matcap_ssao_distance = 0.16
    display.matcap_ssao_samples = 8
    scene.view_settings.exposure = 0.68
    scene.view_settings.gamma = 1.06
    if not studio:
        return

    shading.use_world_space_lighting = studio["rotation_deg"] != 0
    shading.studiolight_rotate_z = radians(studio["rotation_deg"])
    shading.show_shadows = studio["shadow"] > 0
    shading.shadow_intensity = studio["shadow"]
    scene.view_settings.exposure = studio["exposure"]
    if light := studio.get("light"):
        shading.studio_light = f"{light}.sl"
    if direction := studio.get("shadow_direction"):
        largest_component = max(map(abs, direction))
        unit = Vector(tuple(component / largest_component for component in direction))
        display.light_direction = unit.normalized()
    if studio.get("performance") == "fast":
        display.render_aa = "FXAA"
        shading.show_cavity = False
        return
    if cavity := studio.get("cavity"):
        shading.show_cavity = cavity != "off"
        if shading.show_cavity:
            shading.cavity_type = cavity.upper()
    if (ridge := studio.get("cavity_ridge")) is not None:
        shading.cavity_ridge_factor = shading.curvature_ridge_factor = ridge
    if (valley := studio.get("cavity_valley")) is not None:
        shading.cavity_valley_factor = shading.curvature_valley_factor = valley
    if samples := studio.get("anti_aliasing"):
        display.render_aa = str(samples)


def publish_text(path: Path, text: str, encoding: str) -> None:
    """Publish a cache marker without opening an existing temporary path."""
    with NamedTemporaryFile(
        mode="w", encoding=encoding, dir=path.parent, suffix=".tmp", delete=False
    ) as stream:
        staged = Path(stream.name)
        try:
            stream.write(text)
            stream.close()
            staged.replace(path)
        finally:
            staged.unlink(missing_ok=True)


def cycles_device(scene, packet, output):
    configure = run_path(str(Path(__file__).with_name("devices.py")))[
        "configure_device"
    ]
    addons = bpy.context.preferences.addons
    requested = packet.get("device", "cpu")
    previous = packet.get("pinned_device")
    fallback = packet.get("cpu_retry")
    mode = previous["selected"] if previous else "cpu" if fallback else requested
    device = configure(scene.cycles, addons, mode)
    metadata = output / "device.json"
    if index := packet.get("queue_shot"):
        metadata = output / f"device-{index:04d}.json"
        identity = []
        if device["selected"] == "cuda":
            prefs = addons["cycles"].preferences
            identity = sorted(d.id for d in prefs.get_devices_for_type("CUDA") if d.use)
        device["signature"] = [bpy.app.build_hash.decode("ascii"), *identity]
    if previous is not None:
        fields = ("selected", "devices", "signature")
        if any(device[field] != previous[field] for field in fields):
            raise RuntimeError(
                "Cycles device or Blender build changed. Start a new job"
            )
        device = previous
    elif fallback:
        device.update(requested=requested, reason=fallback)
    publish_text(metadata, json.dumps(device) + "\n", "utf-8")


def render(packet, output):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    settings = packet["settings"]
    scene.render.resolution_x, scene.render.resolution_y = settings["resolution"]
    scene.render.resolution_percentage = 100
    scene.render.fps = packet["fps"]
    # Wall-clock stamps would invalidate identical PNGs after a restart.
    scene.render.use_stamp_date = False
    scene.render.use_stamp_render_time = False
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "8"
    scene.render.image_settings.compression = 15
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.world = bpy.data.worlds.new("Sky")
    if packet.get("profile") == "studio":
        scene.render.engine = "BLENDER_WORKBENCH"
        configure_studio(scene, settings.get("studio"))
        scene.world.color = rgb(settings["background"])
    else:
        scene.render.engine = "CYCLES"
        cycles_device(scene, packet, output)
        scene.cycles.samples = settings["samples"]
        scene.cycles.use_denoising = False
        scene.cycles.use_adaptive_sampling = False
        scene.cycles.max_bounces = 1
        scene.cycles.seed = packet["seed"] % 2147483647
        scene.render.use_persistent_data = True
        scene.world.use_nodes = True
        sky = scene.world.node_tree.nodes.get("Background").inputs
        sky["Color"].default_value = (*rgb(settings["background"]), 1)
        sky["Strength"].default_value = 0.7
    camera = settings["camera"]
    bpy.ops.object.camera_add(location=camera["position"])
    scene.camera = bpy.context.object
    scene.camera.data.lens = camera["lens_mm"]
    aim(scene.camera, camera["target"])
    if packet.get("profile") == "studio":
        scene.camera.data.clip_end = 800
    for light in settings.get("lights", []):
        bpy.ops.object.light_add(type="AREA", location=light["position"])
        lamp = bpy.context.object
        lamp.data.energy = light["power"]
        lamp.data.shape = "DISK"
        lamp.data.size = light["size"]
        lamp.data.color = rgb(light["color"])
        aim(lamp, light["target"])
    imported = {}
    parents = {}
    rigs = {}
    for item in packet["objects"]:
        parent = bpy.data.objects.new(item["id"], None)
        scene.collection.objects.link(parent)
        parents[item["id"]] = parent
        place(parent, item["transform"])
        face = []
        if item.get("bones"):
            arm = skeleton(parent, item["bones"])
            rigs[item["id"]] = (arm, face)
        for part in item["parts"]:
            obj = build_part(parent, part)
            if part["primitive"] == "mesh":
                imported[item["id"], part["name"]] = obj.data
            if part.get("bone"):
                attach(obj, arm, part["bone"])
            if part.get("smile"):
                part["neutral"] = [v.co.copy() for v in obj.data.vertices]
            if "blink_origin" in part or part.get("smile"):
                face.append((obj, part))
    skip = set(packet.get("skip", []))
    for frame in packet["frames"]:
        if shot := frame.get("camera"):
            scene.camera.location = shot["position"]
            scene.camera.data.lens = shot["lens_mm"]
            aim(scene.camera, shot["target"])
        for key, transform in frame["transforms"].items():
            place(parents[key], transform)
        for key, channels in frame.get("poses", {}).items():
            pose(*rigs[key], channels)
        if events := frame.get("interactions"):
            interact(events, parents, rigs)
        for key, meshes in frame.get("deformations", {}).items():
            for name, payload in meshes.items():
                mesh = imported[key, name]
                coords = array("f")
                coords.frombytes(b64decode(payload, validate=True))
                if sys.byteorder != "little":
                    coords.byteswap()
                mesh.vertices.foreach_set("co", coords)
                mesh.update()
        # Re-evaluate prior poses for released props without rerendering them.
        if frame["number"] in skip:
            continue
        path = output / f"frame-{frame['number']:04d}.png"
        scene.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        if packet.get("checkpoint"):
            publish_text(
                path.with_suffix(".sha256"),
                sha256(path.read_bytes()).hexdigest(),
                "ascii",
            )


if __name__ == "__main__":
    folder = Path(sys.argv[sys.argv.index("--") + 1])
    render(json.loads((folder / "packet.json").read_text(encoding="utf-8")), folder)

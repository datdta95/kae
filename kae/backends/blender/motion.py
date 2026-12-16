"""Blender-only playback of an isolated skeletal action over imported geometry."""

from bisect import bisect_right
from dataclasses import dataclass, replace
import json
from math import floor, isfinite
from pathlib import Path
import re
from runpy import run_path
import sys

import bpy
from mathutils import Matrix, Quaternion, Vector

_MAX_POINTS = 2_000_000
_ROTATION_CHANNELS = ("rotation_quaternion", "rotation_euler", "rotation_axis_angle")
_TRANSFORM_CHANNELS = (*_ROTATION_CHANNELS, "location", "scale")
_GROUND_WARNING = "Ground alignment shifts the entire model vertically to its skinned mesh floor and does not preserve authored jumps."


@dataclass(frozen=True)
class Segment:
    action: str
    start: int
    count: int
    blend: int
    loop: bool

    @property
    def end(self) -> int:
        return self.start + self.count - 1


def _segments(value: object, frames: int) -> tuple[Segment, ...]:
    if not isinstance(value, list) or len(value) > frames:
        raise ValueError("Invalid motion segments")
    result: list[Segment] = []
    for entry in value:
        if not isinstance(entry, dict) or entry.keys() != {
            "action",
            "start",
            "count",
            "blend",
            "loop",
        }:
            raise ValueError("Invalid motion segment")
        segment = Segment(**entry)
        if (
            not isinstance(segment.action, str)
            or not segment.action.strip()
            or type(segment.start) is not int
            or type(segment.count) is not int
            or type(segment.blend) is not int
            or type(segment.loop) is not bool
            or not 1 <= segment.start <= segment.end <= frames
            or not 0 <= segment.blend < segment.count
        ):
            raise ValueError("Invalid motion segment bounds")
        if result:
            previous = result[-1]
            if (
                segment.blend >= previous.count
                or segment.start != previous.end - segment.blend + 1
                or (len(result) >= 2 and segment.start <= result[-2].end)
            ):
                raise ValueError(
                    "Motion segments must abut or overlap by exactly their blend count, with at most two active"
                )
        elif segment.start != 1 or segment.blend != 0:
            raise ValueError(
                "First motion segment must start at frame 1 without a blend"
            )
        result.append(segment)
    if result and result[-1].end != frames:
        raise ValueError("Last motion segment must end at the request frame count")
    return tuple(result)


@dataclass(frozen=True)
class Request:
    action: str
    frames: int
    fps: int
    loop: bool
    mapping: dict[str, str]
    segments: tuple[Segment, ...] = ()
    ground: bool = False
    plant: bool = False
    displacements: tuple[tuple[float, float, float], ...] = ()
    hidden: tuple[str, ...] = ()

    @classmethod
    def load(cls, path: Path) -> "Request":
        data = json.loads(path.read_text(encoding="utf-8"))
        required = {"action", "frames", "fps", "loop", "mapping"}
        optional = {"segments", "ground", "plant", "displacements", "hidden"}
        if (
            not isinstance(data, dict)
            or not required <= data.keys()
            or data.keys() - required - optional
        ):
            raise ValueError("Invalid motion request")
        request = cls(
            **{key: data[key] for key in required},
            ground=data.get("ground", False),
            plant=data.get("plant", False),
        )
        if not isinstance(request.action, str) or not request.action.strip():
            raise ValueError("Select an imported action name")
        if (
            type(request.frames) is not int
            or type(request.fps) is not int
            or not 1 <= request.fps <= 60
            or not 1 <= request.frames <= min(1200, 20 * request.fps)
        ):
            raise ValueError("Motion sampling allows 1–60 fps and at most 20 seconds")
        if type(request.loop) is not bool or not isinstance(request.mapping, dict):
            raise ValueError("Invalid loop flag or bone mapping")
        if any(
            not isinstance(source, str)
            or not source.strip()
            or not isinstance(target, str)
            or not target.strip()
            for source, target in request.mapping.items()
        ):
            raise ValueError("Bone mapping requires nonempty donor and target names")
        if len(set(request.mapping.values())) != len(request.mapping):
            raise ValueError("Bone mapping must be one-to-one")
        if type(request.ground) is not bool or type(request.plant) is not bool:
            raise ValueError("Invalid ground or plant flag")
        segments = _segments(data.get("segments", []), request.frames)
        if segments and (request.action != segments[0].action or request.loop):
            raise ValueError(
                "Segmented motion requires the first action and no global loop"
            )
        displacements = data.get("displacements", [])
        if (
            not isinstance(displacements, list)
            or len(displacements) not in (0, request.frames)
            or any(
                not isinstance(vector, list)
                or len(vector) != 3
                or any(
                    type(axis) not in (int, float) or not isfinite(axis)
                    for axis in vector
                )
                for vector in displacements
            )
        ):
            raise ValueError("Displacements must contain a finite XYZ offset per frame")
        hidden = data.get("hidden", [])
        if not isinstance(hidden, list) or any(
            not isinstance(name, str) or not name.strip() for name in hidden
        ):
            raise ValueError("Hidden meshes must be a list of names")
        return replace(
            request,
            segments=segments,
            displacements=tuple(tuple(vector) for vector in displacements),
            hidden=tuple(hidden),
        )


def _source(folder: Path, stem: str, required: bool) -> Path | None:
    paths = [folder / f"{stem}.{suffix}" for suffix in ("glb", "fbx")]
    paths = [path for path in paths if path.is_symlink() or path.exists()]
    if not paths and not required:
        return None
    if len(paths) != 1 or paths[0].is_symlink() or not paths[0].is_file():
        raise ValueError(f"Expected exactly one regular {stem}.glb or {stem}.fbx")
    return paths[0]


def _rig() -> bpy.types.Object:
    rigs = [obj for obj in bpy.context.scene.objects if obj.type == "ARMATURE"]
    if len(rigs) != 1 or not rigs[0].pose.bones:
        raise ValueError("Skeletal motion requires exactly one nonempty armature")
    return rigs[0]


def _reset_pose(arm: bpy.types.Object) -> None:
    for obj in bpy.context.scene.objects:
        obj.animation_data_clear()
        if obj.type == "MESH" and obj.data.shape_keys is not None:
            obj.data.shape_keys.animation_data_clear()
    arm.data.pose_position = "POSE"
    for bone in arm.pose.bones:
        bone.matrix_basis = Matrix.Identity(4)


def _channel_paths(arm: bpy.types.Object, channels: tuple[str, ...]) -> dict[str, str]:
    return {
        bone.path_from_id(channel): bone.name
        for bone in arm.pose.bones
        for channel in channels
    }


def _curves(action: bpy.types.Action, slot: bpy.types.ActionSlot) -> list:
    return [
        curve
        for layer in action.layers
        for strip in layer.strips
        for bag in strip.channelbags
        if bag.slot_handle == slot.handle
        for curve in bag.fcurves
    ]


def _select_action(
    arm: bpy.types.Object, name: str
) -> tuple[bpy.types.Action, bpy.types.ActionSlot | None, set[str]]:
    action = bpy.data.actions.get(name)
    if action is None:
        raise ValueError(f"Unknown imported action: {name!r}")
    paths = _channel_paths(arm, _TRANSFORM_CHANNELS)
    rotations = _channel_paths(arm, _ROTATION_CHANNELS)
    if action.is_action_layered:
        matches = [
            (slot, _curves(action, slot))
            for slot in action.slots
            if slot.target_id_type == "OBJECT"
        ]
    else:
        matches = [(None, list(action.fcurves))]
    matches = [
        (slot, curves)
        for slot, curves in matches
        if any(
            curve.data_path in paths and (curve.keyframe_points or curve.sampled_points)
            for curve in curves
        )
    ]
    if len(matches) > 1:
        matches = [
            (slot, curves)
            for slot, curves in matches
            if slot.identifier == f"OB{arm.name}"
        ]
    if len(matches) != 1:
        raise ValueError(f"Action {name!r} needs one compatible nonempty armature slot")
    slot, curves = matches[0]
    rotating = {
        rotations[curve.data_path]
        for curve in curves
        if curve.data_path in rotations
        and (curve.keyframe_points or curve.sampled_points)
    }
    return action, slot, rotating


def _bind_action(
    arm: bpy.types.Object, action: bpy.types.Action, slot: bpy.types.ActionSlot | None
) -> None:
    _reset_pose(arm)
    _assign_action(arm, action, slot)


def _assign_action(
    arm: bpy.types.Object, action: bpy.types.Action, slot: bpy.types.ActionSlot | None
) -> None:
    animation = arm.animation_data_create()
    animation.use_nla = False
    animation.action = action
    if slot is not None:
        animation.action_slot = slot


def _frame_times(
    action: bpy.types.Action, request: Request, segment: Segment | None = None
):
    scene = bpy.context.scene
    start, end = action.frame_range
    if not isfinite(start) or not isfinite(end) or end < start:
        raise ValueError("Invalid imported action frame range")
    step = (scene.render.fps / scene.render.fps_base) / request.fps
    span = end - start
    count = segment.count if segment is not None else request.frames
    loop = segment.loop if segment is not None else request.loop
    for index in range(count):
        offset = index * step
        offset = offset % span if loop and span else min(offset, span)
        yield start + offset


def _seek(time: float) -> None:
    frame = floor(time)
    bpy.context.scene.frame_set(frame, subframe=time - frame)


@dataclass
class _Clip:
    segment: Segment
    action: bpy.types.Action
    slot: bpy.types.ActionSlot | None
    times: tuple[float, ...]


def _blend_basis(first: Matrix, second: Matrix, weight: float) -> Matrix:
    location_a, rotation_a, scale_a = first.decompose()
    location_b, rotation_b, scale_b = second.decompose()
    return Matrix.LocRotScale(
        location_a.lerp(location_b, weight),
        rotation_a.slerp(rotation_b, weight),
        scale_a.lerp(scale_b, weight),
    )


class _Timeline:
    """Evaluate the raw pose for at most two active segments at a frame."""

    def __init__(self, request: Request, arm: bpy.types.Object) -> None:
        self.arm = arm
        self.nodes = (arm, *arm.pose.bones)
        self.rest = (
            arm.matrix_basis.copy(),
            *(Matrix.Identity(4) for _ in arm.pose.bones),
        )
        self.clips = []
        self.rotations: dict[str, set[str]] = {}
        segments = request.segments or (
            Segment(request.action, 1, request.frames, 0, request.loop),
        )
        for segment in segments:
            action, slot, rotations = _select_action(arm, segment.action)
            self.rotations[segment.action] = rotations
            self.clips.append(
                _Clip(
                    segment, action, slot, tuple(_frame_times(action, request, segment))
                )
            )
        self.starts = [clip.segment.start for clip in self.clips]
        _reset_pose(arm)

    def _raw(self, clip: _Clip, frame: int) -> None:
        self.arm.animation_data_clear()
        for node, rest in zip(self.nodes, self.rest, strict=True):
            node.matrix_basis = rest
        _assign_action(self.arm, clip.action, clip.slot)
        _seek(clip.times[frame - clip.segment.start])

    def apply(self, frame: int) -> None:
        index = bisect_right(self.starts, frame) - 1
        current = self.clips[index]
        if not index or self.clips[index - 1].segment.end < frame:
            self._raw(current, frame)
            return
        self._raw(self.clips[index - 1], frame)
        first = [node.matrix_basis.copy() for node in self.nodes]
        self._raw(current, frame)
        second = [node.matrix_basis.copy() for node in self.nodes]
        self.arm.animation_data_clear()
        time = (frame - current.segment.start + 1) / (current.segment.blend + 1)
        weight = time * time * (3 - 2 * time)
        for node, a, b in zip(self.nodes, first, second, strict=True):
            node.matrix_basis = _blend_basis(a, b, weight)
        bpy.context.view_layer.update()


@dataclass
class Donor:
    parents: dict[str, str | None]
    axes: dict[str, Quaternion]
    rotating: set[str]
    rotations: list[dict[str, Quaternion]]


def _parents(arm: bpy.types.Object) -> dict[str, str | None]:
    return {
        bone.name: bone.parent.name if bone.parent else None for bone in arm.data.bones
    }


def _axis(arm_orientation: Quaternion, bone: bpy.types.Bone) -> Quaternion:
    return (arm_orientation @ bone.matrix_local.to_quaternion()).normalized()


def _orientation(arm: bpy.types.Object) -> Quaternion:
    determinant = arm.matrix_world.to_3x3().determinant()
    if not isfinite(determinant) or determinant <= 0:
        raise ValueError("Retargeting requires a nonsingular, unmirrored armature")
    return arm.matrix_world.to_quaternion().normalized()


def _donor_motion(request: Request, arm: bpy.types.Object) -> Donor:
    parents = _parents(arm)
    if request.mapping.keys() - parents.keys():
        raise ValueError("Bone mapping names an unknown donor bone")
    orientation = _orientation(arm)
    timeline = _Timeline(request, arm) if request.segments else None
    if timeline is not None:
        rotations = timeline.rotations
        samples = range(1, request.frames + 1)
    else:
        action, slot, rotating = _select_action(arm, request.action)
        _bind_action(arm, action, slot)
        rotations = {request.action: rotating}
        samples = _frame_times(action, request)
    rotating = set().union(*rotations.values())
    selected = (rotating & request.mapping.keys()) if request.mapping else rotating
    for name, bones in rotations.items():
        if not selected.intersection(bones):
            raise ValueError(f"Retarget action {name!r} has no mapped bone rotations")
    if len(selected) * request.frames > _MAX_POINTS:
        raise ValueError("Donor action exceeds the rotation sampling budget")
    axes = {name: _axis(orientation, arm.data.bones[name]) for name in selected}
    output = []
    names = sorted(selected)
    for sample in samples:
        if timeline is not None:
            timeline.apply(sample)
        else:
            _seek(sample)
        output.append(
            {name: arm.pose.bones[name].matrix_basis.to_quaternion() for name in names}
        )
    return Donor(parents, axes, rotating, output)


def _nearest_mapped(
    name: str, parents: dict[str, str | None], mapped: set[str]
) -> str | None:
    ancestor = parents[name]
    while ancestor is not None and ancestor not in mapped:
        ancestor = parents[ancestor]
    return ancestor


_SIDE = {"l": "left", "left": "left", "r": "right", "right": "right"}
_ALIASES = {
    "pelvis": "hips",
    "arm": "upperarm",
    "forearm": "lowerarm",
    "thigh": "upperleg",
    "upleg": "upperleg",
    "shin": "lowerleg",
    "calf": "lowerleg",
    "toebase": "toes",
}


def _bone_key(name: str) -> tuple[str, str] | None:
    """Normalize common namespace, separator, case, side and joint conventions."""
    local = re.split(r"[:|/]", name)[-1]
    separated = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", local)
    parts = re.findall(r"[a-z0-9]+", separated.lower())
    if parts and parts[0] in {"mixamorig", "bip01", "bip001"}:
        parts.pop(0)
    side = _SIDE[parts.pop(0)] if parts and parts[0] in _SIDE else ""
    if parts and parts[-1] in _SIDE:
        suffix = _SIDE[parts.pop()]
        if side and side != suffix:
            return None
        side = suffix
    if not parts:
        return None
    key = "".join(parts)
    return _ALIASES.get(key, key), side


def _automatic_mapping(
    parents: dict[str, str | None], target: set[str], animated: set[str]
) -> dict[str, str]:
    exact = parents.keys() & target
    mapping = {name: name for name in sorted(exact)}
    # An alias elsewhere in the rig cannot contribute to the animated pose.
    relevant = set()
    for name in animated:
        ancestor = name
        while ancestor is not None and ancestor not in relevant:
            relevant.add(ancestor)
            ancestor = parents[ancestor]
    groups = []
    for remaining in (relevant - exact, target - exact):
        by_key = {}
        for name in sorted(remaining):
            key = _bone_key(name)
            if key is not None:
                by_key.setdefault(key, []).append(name)
        groups.append(by_key)
    source_groups, target_groups = groups
    for key, names in source_groups.items():
        candidates = target_groups.get(key, [])
        if len(names) == len(candidates) == 1:
            mapping[names[0]] = candidates[0]
    return mapping


def _retarget_map(
    request: Request, donor: Donor, target: bpy.types.Object
) -> dict[str, str]:
    parents = _parents(target)
    mapping = request.mapping or _automatic_mapping(
        donor.parents, set(parents), donor.rotating
    )
    if not request.mapping and not donor.rotating.issubset(mapping):
        missing = sorted(donor.rotating.difference(mapping))
        raise ValueError(
            f"Incompatible rigs: no unambiguous match for animated bones {missing[:6]!r}"
        )
    if set(mapping.values()) - parents.keys():
        raise ValueError("Bone mapping names an unknown target bone")
    sources = set(mapping)
    targets = set(mapping.values())
    for source, name in mapping.items():
        ancestor = _nearest_mapped(source, donor.parents, sources)
        expected = mapping[ancestor] if ancestor is not None else None
        if _nearest_mapped(name, parents, targets) != expected:
            raise ValueError(
                f"Incompatible mapped bone ancestry at {source!r} → {name!r}"
            )
    return dict(sorted(mapping.items()))


def _retarget(
    request: Request, donor: Donor, arm: bpy.types.Object
) -> tuple[
    dict[str, tuple[bpy.types.PoseBone, Quaternion, Quaternion]],
    dict[str, str],
    list[str],
]:
    mapping = _retarget_map(request, donor, arm)
    orientation = _orientation(arm)
    _reset_pose(arm)
    conversions = {}
    for source, target in mapping.items():
        if source in donor.axes:
            rotation = (
                _axis(orientation, arm.data.bones[target]).inverted()
                @ donor.axes[source]
            )
            bone = arm.pose.bones[target]
            bone.rotation_mode = "QUATERNION"
            conversions[source] = (bone, rotation, rotation.inverted())
    warnings = [
        "Retarget applies local bone rotations only. Donor translations and scales are omitted."
    ]
    if donor.rotating.difference(mapping):
        warnings.append("Unmapped donor rotations are omitted.")
    if not request.mapping and any(
        source != target for source, target in mapping.items()
    ):
        warnings.append("Automatic retarget used unambiguous bone name aliases.")
    return conversions, mapping, warnings


def _mesh_vertices(arm: bpy.types.Object):
    """Follow the static importer's evaluated mesh and vertex order."""
    depsgraph = bpy.context.evaluated_depsgraph_get()
    for obj in sorted(bpy.context.scene.objects, key=lambda item: item.name):
        if obj.type != "MESH":
            continue
        if any(
            modifier.type != "ARMATURE" or modifier.object != arm
            for modifier in obj.modifiers
        ):
            raise ValueError(
                f"Unsupported modifier for skeletal playback: {obj.name!r}"
            )
        evaluated = obj.evaluated_get(depsgraph)
        mesh = evaluated.to_mesh(preserve_all_data_layers=True, depsgraph=depsgraph)
        try:
            mesh.calc_loop_triangles()
            if mesh.loop_triangles:
                yield obj.name, mesh, evaluated.matrix_world
        finally:
            evaluated.to_mesh_clear()


def _sample_mesh(arm: bpy.types.Object, layout: dict[str, tuple[int, int]]) -> dict:
    frame = {}
    for name, mesh, matrix in _mesh_vertices(arm):
        if layout.get(name) != (len(mesh.vertices), len(mesh.loop_triangles)):
            raise ValueError(f"Mesh topology changed during motion: {name!r}")
        vertices = [list(matrix @ vertex.co) for vertex in mesh.vertices]
        if any(not isfinite(value) for vertex in vertices for value in vertex):
            raise ValueError(f"Non-finite vertex coordinate during motion: {name!r}")
        frame[name] = vertices
    if frame.keys() != layout.keys():
        raise ValueError("Imported mesh names changed during motion")
    return frame


def _bound_mesh_names(
    arm: bpy.types.Object, layout: dict[str, tuple[int, int]]
) -> tuple[set[str], set[str]]:
    skinned = set()
    attached = set()
    for obj in bpy.context.scene.objects:
        if obj.name not in layout:
            continue
        if any(mod.type == "ARMATURE" and mod.object == arm for mod in obj.modifiers):
            skinned.add(obj.name)
        elif obj.parent == arm and obj.parent_type == "BONE":
            attached.add(obj.name)
    return skinned, attached


def _floor_offset(frame: dict, bound: set[str]) -> float:
    return -min(vertex[2] for name in bound for vertex in frame[name])


def _shift_floor(frame: dict, offset: float) -> None:
    if offset:
        for vertices in frame.values():
            for vertex in vertices:
                vertex[2] += offset


def main(folder: Path) -> None:
    load = run_path(str(Path(__file__).with_name("importer.py")))["_load"]
    request = Request.load(folder / "request.json")
    source = _source(folder, "source", required=True)
    donor_path = _source(folder, "donor", required=False)
    donor = None
    if donor_path is not None:
        load(donor_path)
        donor = _donor_motion(request, _rig())
    elif request.mapping:
        raise ValueError("Explicit bone mapping requires a donor asset")

    load(source)
    arm = _rig()
    layout = {
        name: (len(mesh.vertices), len(mesh.loop_triangles))
        for name, mesh, _ in _mesh_vertices(arm)
    }
    if not layout:
        raise ValueError("Target has no triangle meshes")
    skinned, attached = _bound_mesh_names(arm, layout)
    if not (skinned or attached):
        raise ValueError("Target armature has no bound mesh")
    ground_meshes = skinned.difference(request.hidden) or attached.difference(
        request.hidden
    )
    if request.ground and not ground_meshes:
        raise ValueError("Ground alignment needs a visible bound mesh")
    if sum(vertices for vertices, _ in layout.values()) * request.frames > _MAX_POINTS:
        raise ValueError("Motion exceeds 2,000,000 vertex samples")
    resolved_mapping: dict[str, str] = {}
    warnings: list[str] = []
    timeline = None
    if donor is None and (request.segments or request.plant):
        timeline = _Timeline(request, arm)
        samples = range(1, request.frames + 1)
    elif donor is None:
        action, slot, _ = _select_action(arm, request.action)
        _bind_action(arm, action, slot)
        samples = _frame_times(action, request)
    else:
        conversions, resolved_mapping, warnings = _retarget(request, donor, arm)
        samples = donor.rotations

    foot = None
    if request.plant:
        foot = run_path(str(Path(__file__).with_name("foot.py")))
        plant_state = foot["init"](arm)
        retarget_base = arm.matrix_basis.copy()
        warnings.append(
            "Foot planting uses bounded ankle IK with horizontal stance anchors."
        )
    if request.ground:
        warnings.append(_GROUND_WARNING)

    staged = folder / "motion.tmp"
    try:
        with staged.open("w", encoding="utf-8") as stream:
            stream.write('{"frames":[')
            for index, sample in enumerate(samples):
                if foot is not None:
                    foot["reset"](plant_state)
                if timeline is not None:
                    timeline.apply(sample)
                elif donor is None:
                    _seek(sample)
                else:
                    if foot is not None:
                        arm.matrix_basis = retarget_base
                        for bone in arm.pose.bones:
                            bone.matrix_basis = Matrix.Identity(4)
                    for name, rotation in sample.items():
                        bone, convert, inverse = conversions[name]
                        bone.rotation_quaternion = (
                            convert @ rotation @ inverse
                        ).normalized()
                    bpy.context.view_layer.update()

                if foot is not None:
                    arm.animation_data_clear()
                    displacement = Vector(
                        request.displacements[index]
                        if request.displacements
                        else (0, 0, 0)
                    )
                    foot["plant"](plant_state, arm, displacement)
                    bpy.context.view_layer.update()
                frame = _sample_mesh(arm, layout)
                if request.ground:
                    _shift_floor(frame, _floor_offset(frame, ground_meshes))
                if index:
                    stream.write(",")
                json.dump(
                    frame,
                    stream,
                    allow_nan=False,
                    separators=(",", ":"),
                )
            stream.write('],"mapped_bones":')
            json.dump(sorted(resolved_mapping.values()), stream)
            stream.write(',"resolved_mapping":')
            json.dump(resolved_mapping, stream)
            stream.write(',"warnings":')
            json.dump(warnings, stream)
            stream.write("}")
        staged.replace(folder / "motion.json")
    finally:
        staged.unlink(missing_ok=True)


if __name__ == "__main__":
    folder = Path(sys.argv[sys.argv.index("--") + 1]).absolute()
    try:
        main(folder)
    except Exception as exc:
        (folder / "error.txt").write_text(str(exc) + "\n", encoding="utf-8")
        raise

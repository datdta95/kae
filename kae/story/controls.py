"""Optional world-space controls baked into ordinary solid tracks."""

from bisect import bisect_right
from functools import lru_cache
from math import atan2, degrees, hypot
from bisect import bisect_left
from typing import TYPE_CHECKING, Annotated

from pydantic import Field, model_validator

from ..animation import Keyframe, Track, smootherstep
from ..character.ik import solve_two_bone
from .floor import Floor, surface
from .terrain import Terrain
from ..core.validation import Name, Text
from ..scene import Solid
from ..scene.geometry import Data, Point, Transform, Vector, primitive

if TYPE_CHECKING:
    from . import Asset, Take

type Frame = Annotated[int, Field(ge=1, le=43200)]


class Cue(Data):
    start: Frame = 1
    end: Frame
    ease: int = Field(default=0, ge=0, le=21600)

    def weight(self, f: int) -> float:
        if not self.start <= f <= self.end:
            return 0.0
        if not self.ease:
            return 1.0
        return smootherstep(
            min(1.0, (f - self.start) / self.ease, (self.end - f) / self.ease)
        )


class Plant(Cue):
    group: Name
    ground: float = Field(default=0, ge=-1e12, le=1e12)


class Look(Cue):
    target: Vector | Name
    yaw: float = Field(default=30, gt=0, le=75)
    pitch: float = Field(default=15, gt=0, le=45)


class Goal(Data):
    frame: Frame
    position: Vector


class Limb(Data):
    anchor: Text
    offset: Vector
    upper: Text
    lower: Text
    foot: Text
    pole: Vector
    goals: list[Goal] = Field(min_length=1, max_length=480)

    def goal(self, frame: int) -> Point:
        i = bisect_right(self.goals, frame, key=lambda key: key.frame)
        if not i or i == len(self.goals):
            return tuple(self.goals[max(0, i - 1)].position)
        a, b = self.goals[i - 1 : i + 1]
        u = smootherstep((frame - a.frame) / (b.frame - a.frame))
        return tuple(x + (y - x) * u for x, y in zip(a.position, b.position))


class Constraints(Data):
    limbs: list[Limb] = Field(default_factory=list, max_length=16)
    plants: list[Plant] = Field(default_factory=list, max_length=64)
    looks: list[Look] = Field(default_factory=list, max_length=64)

    @model_validator(mode="after")
    def order(self) -> "Constraints":
        for cue in [*self.plants, *self.looks]:
            if cue.end - cue.start < 2 * cue.ease:
                raise ValueError("Invalid constraint interval or ease")
        for limb in self.limbs:
            if any(a.frame >= b.frame for a, b in zip(limb.goals, limb.goals[1:])):
                raise ValueError("IK goal frames must increase")
        return self

    def check(self, shot: "Take", actor: str, asset: "Asset") -> None:
        ids = {p.id for p in asset.parts}
        written = set()
        anchors = {limb.anchor for limb in self.limbs}
        if not anchors <= ids:
            raise ValueError("Missing IK anchor")
        for limb in self.limbs:
            parts = {limb.upper, limb.lower, limb.foot}
            if (
                len(parts) != 3
                or not parts <= ids
                or parts & (written | anchors)
                or limb.goals[-1].frame > shot.frames
            ):
                raise ValueError("Invalid IK chain or goal")
            written.update(parts)
        used = {}
        for cue in [*self.plants, *self.looks]:
            if cue.end > shot.frames:
                raise ValueError("Constraint extends beyond shot")
            if isinstance(cue, Look):
                if isinstance(cue.target, str) and (
                    cue.target == actor or cue.target not in shot.objects
                ):
                    raise ValueError("Invalid gaze target")
                if not any("eye" in p.groups for p in asset.parts):
                    raise ValueError("Gaze requires eye group")
                affected = _face(asset)
            else:
                affected = {p.id for p in asset.parts if cue.group in p.groups}
            if not affected or affected & (written | anchors):
                raise ValueError("Missing or conflicting constraint parts")
            for part in affected:
                intervals = used.setdefault(part, [])
                if any(a <= cue.end and b >= cue.start for a, b in intervals):
                    raise ValueError("Overlapping constraints on same part")
                intervals.append((cue.start, cue.end))


def _face(asset: "Asset") -> set[str]:
    return {
        p.id
        for p in asset.parts
        if set(p.groups)
        & {"eye", "mouth", "head", "trunk", "pupil", "browL", "browR", "cheek", "jaw"}
        or p.id == asset.mouth
    }


@lru_cache(maxsize=256)
def _extent(kind: str, rotation: Point, scale: Point) -> float:
    t = Transform(rotation_deg=list(rotation), scale=list(scale))
    return min(t.apply(v)[2] for v in primitive(kind)[0])


def _bottom(part: Solid, t: Transform) -> float:
    return t.position[2] + _extent(
        part.primitive, tuple(t.rotation_deg), tuple(t.scale)
    )


def _clearance(terrain: Terrain | Floor | None, part: Solid, t: Transform) -> float:
    if terrain is None:
        return -_bottom(part, t)
    vertices, faces = primitive(part.primitive)
    world = list(map(t.apply, vertices))
    required = max(terrain.height(x, y) - z for x, y, z in world)
    if isinstance(terrain, Floor):
        return required

    # A grid summit can lie inside a sole even when all corners clear it.
    # Intersect vertical grid rays with the projected triangles of the solid.
    def nodes(axis: int, count: int) -> range:
        values = [v[axis] for v in world]
        coords = range(count)

        def pos(i: int) -> float:
            return terrain.origin[axis] + i * terrain.spacing

        return range(
            bisect_left(coords, min(values), key=pos),
            bisect_right(coords, max(values), key=pos),
        )

    xs = nodes(0, len(terrain.heights[0]))
    ys = nodes(1, len(terrain.heights))
    if not xs or not ys:
        return required
    for face in faces:
        ax, ay, az = world[face[0]]
        for n in range(1, len(face) - 1):
            bx, by, bz = world[face[n]]
            cx, cy, cz = world[face[n + 1]]
            det = (bx - ax) * (cy - ay) - (cx - ax) * (by - ay)
            if not det:
                continue
            for j in ys:
                y = terrain.origin[1] + j * terrain.spacing
                if not min(ay, by, cy) <= y <= max(ay, by, cy):
                    continue
                for i in xs:
                    x = terrain.origin[0] + i * terrain.spacing
                    u = ((x - ax) * (cy - ay) - (y - ay) * (cx - ax)) / det
                    v = ((y - ay) * (bx - ax) - (x - ax) * (by - ay)) / det
                    if u >= -1e-10 and v >= -1e-10 and u + v <= 1 + 1e-10:
                        required = max(
                            required,
                            terrain.heights[j][i]
                            - (az + u * (bz - az) + v * (cz - az)),
                        )
    return required


def _segment(t: Transform, a: Point, b: Point) -> None:
    x, y, z = (u - v for u, v in zip(a, b))
    t.position = [(u + v) * 0.5 for u, v in zip(a, b)]
    # Local +Z points back toward the parent. Keep roll stable near vertical.
    t.rotation_deg = [degrees(atan2(-y, hypot(x, z))), degrees(atan2(x, z)), 0.0]


def dependencies(shot: "Take", assets: dict[str, "Asset"]) -> set[tuple[str, str]]:
    """Sample only control inputs densely, using absolute shot time."""
    inputs = set()
    for grip in shot.grips:
        inputs.add((grip.actor, grip.part))
        inputs.update(
            (grip.prop, p.id) for p in assets[shot.objects[grip.prop].asset].parts
        )
    for actor, obj in shot.objects.items():
        if not (ctrl := obj.controls):
            continue
        asset = assets[obj.asset]
        for limb in ctrl.limbs:
            inputs.update(
                (actor, k) for k in (limb.anchor, limb.upper, limb.lower, limb.foot)
            )
        groups = {c.group for c in ctrl.plants}
        inputs.update(
            (actor, p.id) for p in asset.parts if groups.intersection(p.groups)
        )
        if ctrl.looks:
            inputs.update((actor, k) for k in _face(asset))
        for cue in ctrl.looks:
            if isinstance(cue.target, str):
                parts = assets[shot.objects[cue.target].asset].parts
                eyes = [p for p in parts if "eye" in p.groups]
                inputs.update((cue.target, p.id) for p in eyes or parts)
    return inputs


def bake(
    shot: "Take",
    assets: dict[str, "Asset"],
    solids: list[Solid],
    tracks: list[Track],
    contacts: dict[tuple[str, str, int], Point],
    start: int,
    count: int,
) -> None:
    """Read only pre-constraint poses so actor order cannot affect targeting."""
    if not any(obj.controls or obj.ground_anchor for obj in shot.objects.values()):
        return
    terrain = surface(shot, assets) if shot.floor else shot.terrain
    base = {s.id: s for s in solids}
    motion = {t.object_id: t for t in tracks}
    updated = {}

    def sample(actor: str, part: str, f: int) -> Transform:
        key = f"{actor}.{part}"
        if key in motion:
            return motion[key]._sample(f - start + 1)
        return base[key].transform.model_copy(deep=True)

    if terrain:
        for actor, obj in shot.objects.items():
            if not obj.ground_anchor:
                continue
            frames = range(start, start + count)
            heights = [
                terrain.height(*sample(actor, obj.ground_anchor, f).position[:2])
                for f in frames
            ]
            for part in assets[obj.asset].parts:
                k = f"{actor}.{part.id}"
                values = []
                for i, f in enumerate(frames):
                    t = sample(actor, part.id, f)
                    t.position[2] += heights[i]
                    values.append(
                        Keyframe(
                            frame=i + 1,
                            transform=Transform.model_validate(t.model_dump()),
                        )
                    )
                base[k].transform = values[0].transform
                motion[k] = Track(object_id=k, keyframes=values)
        tracks[:] = list(motion.values())

    def focus(actor: str, f: int) -> Point:
        parts = assets[shot.objects[actor].asset].parts
        eyes = [p for p in parts if "eye" in p.groups]
        centers = [sample(actor, p.id, f).position for p in eyes or parts]
        return tuple(sum(axis) / len(centers) for axis in zip(*centers))

    for actor, obj in shot.objects.items():
        controls = obj.controls
        if not controls:
            continue
        asset = assets[obj.asset]
        parts = {p.id: p for p in asset.parts}
        face = _face(asset)
        groups = {
            c.group: {p.id for p in asset.parts if c.group in p.groups}
            for c in controls.plants
        }
        ids = {
            k for limb in controls.limbs for k in (limb.upper, limb.lower, limb.foot)
        }
        joints = {
            limb.lower: "knee" + side
            for limb in controls.limbs
            for side in ("L", "R")
            if limb.lower == "shin" + side
            and "knee" + side in parts
            and "joint" + side in parts["knee" + side].groups
        }
        ids.update(joints.values())
        if controls.looks:
            ids.update(face)
        for group in groups.values():
            ids.update(group)
        keys = {k: [] for k in sorted(ids)}
        for f in range(start, start + count):
            pose = {k: sample(actor, k, f) for k in keys}
            for limb in controls.limbs:
                a = sample(actor, limb.anchor, f)
                a.scale = [obj.size] * 3
                root = a.apply(tuple(limb.offset))
                upper, lower, foot = (
                    pose[k] for k in (limb.upper, limb.lower, limb.foot)
                )
                target = list(limb.goal(f))
                if terrain:
                    nx, ny, nz = terrain.normal(*target[:2])
                    foot.rotation_deg = [
                        degrees(atan2(-ny, hypot(nx, nz))),
                        degrees(atan2(nx, nz)),
                        0.0,
                    ]
                    foot.position = [target[0], target[1], 0.0]
                    target[2] += _clearance(terrain, parts[limb.foot], foot)
                else:
                    target[2] += foot.position[2] - _bottom(parts[limb.foot], foot)
                knee, end = solve_two_bone(
                    root,
                    tuple(target),
                    tuple(limb.pole),
                    upper.scale[2],
                    lower.scale[2],
                )
                _segment(upper, root, knee)
                _segment(lower, knee, end)
                if limb.lower in joints:
                    pose[joints[limb.lower]].position = list(knee)
                foot.position = list(end)
            for plant in controls.plants:
                w = plant.weight(f)
                if w:
                    members = groups[plant.group]
                    for k in members:
                        t = pose[k]
                        for i in (0, 1):
                            fixed = contacts[actor, k, plant.start][i]
                            t.position[i] += w * (fixed - t.position[i])
                    dz = plant.ground + max(
                        _clearance(terrain, parts[k], pose[k]) for k in members
                    )
                    for k in members:
                        pose[k].position[2] += w * dz
            for look in controls.looks:
                w = look.weight(f)
                if not w:
                    continue
                origin = focus(actor, f)
                pivot = list(origin)
                pivot[1] = sum(pose[k].position[1] for k in sorted(face)) / len(face)
                target = (
                    focus(look.target, f)
                    if isinstance(look.target, str)
                    else look.target
                )
                x, y, z = (u - v for u, v in zip(target, pivot))
                if hypot(x, y, z) < 1e-9:
                    continue
                yaw = w * max(
                    -look.yaw,
                    min(look.yaw, degrees(atan2(x, abs(y))) if x or y else 0.0),
                )
                pitch = w * max(
                    -look.pitch, min(look.pitch, -degrees(atan2(z, hypot(x, y))))
                )
                turn = Transform(position=pivot, rotation_deg=[pitch, 0.0, yaw])
                for k in face:
                    t = pose[k]
                    t.position = list(
                        turn.apply(tuple(u - v for u, v in zip(t.position, pivot)))
                    )
                    t.rotation_deg[0] += pitch
                    t.rotation_deg[2] += yaw
            for k, t in pose.items():
                keys[k].append(
                    Keyframe(
                        frame=f - start + 1,
                        transform=Transform.model_validate(t.model_dump()),
                    )
                )
        for k, values in keys.items():
            updated[f"{actor}.{k}"] = values
    tracks[:] = [track for track in tracks if track.object_id not in updated]
    for key, values in updated.items():
        base[key].transform = values[0].transform
        if any(v.transform != values[0].transform for v in values[1:]):
            tracks.append(Track(object_id=key, keyframes=values))

"""Coordinate hip, torso and arm targets before leg and gaze constraints."""

from math import sin, tau
from typing import TYPE_CHECKING, Literal
from pydantic import Field
from ..scene.geometry import Data, Transform, Vector
from ..animation import Keyframe, Track, smootherstep
from ..character.ik import solve_two_bone
from .controls import Frame, _segment
from .dynamics import Body, simulate

if TYPE_CHECKING:
    from . import Take, Asset
    from ..scene import Solid


class Physics(Data):
    bodies: list[Body] = Field(min_length=1, max_length=32)
    gravity: float = Field(default=9.81, ge=0, le=1000)
    floor: float = Field(default=0, ge=-1e6, le=1e6)


class Gesture(Data):
    start: Frame
    end: Frame
    turn: float = Field(default=0, ge=-160, le=160)
    bend: float = Field(default=0, ge=-35, le=60)
    lower: float = Field(default=0, ge=0, le=0.45)
    hand: Literal["L", "R"] | None = None
    target: Vector | None = None

    def gain(self, f: int) -> float:
        if not self.start <= f <= self.end:
            return 0.0
        return smootherstep(
            min(1.0, min(f - self.start, self.end - f) * 2.6 / (self.end - self.start))
        )


def check(shot: "Take", assets: dict[str, "Asset"]) -> None:
    if shot.physics:
        bodies = shot.physics.bodies
        if len({b.actor for b in bodies}) != len(bodies):
            raise ValueError("Duplicate body")
        if shot.frames > 480:
            raise ValueError("Dynamic shot exceeds 480 frames")
        for b in bodies:
            obj = shot.objects.get(b.actor)
            if (
                not obj
                or obj.plays
                or obj.controls
                or obj.gestures
                or obj.ground_anchor
                or b.actor == shot.floor
                or any(g.prop == b.actor for g in shot.grips)
            ):
                raise ValueError("Body needs an independent placement")
            if obj.position[2] < shot.physics.floor + b.radius - 1e-8:
                raise ValueError("Body starts below floor")
    for obj in shot.objects.values():
        if not obj.gestures:
            continue
        ids = {p.id for p in assets[obj.asset].parts}
        end = 0
        for cue in obj.gestures:
            if not (end < cue.start < cue.end <= shot.frames) or "hip" not in ids:
                raise ValueError("Gestures require hip and ordered intervals")
            if bool(cue.hand) != (cue.target is not None):
                raise ValueError("Reach requires hand and target")
            if cue.hand and not all(
                k + cue.hand in ids for k in ("upper", "fore", "arm")
            ):
                raise ValueError("Reach requires upper, fore and arm parts")
            end = cue.end


def adjust(
    shot: "Take",
    assets: dict[str, "Asset"],
    solids: list["Solid"],
    tracks: list[Track],
    start: int,
    count: int,
) -> None:
    physical = {}
    if shot.physics:
        p = shot.physics
        physical = simulate(
            p.bodies,
            {b.actor: shot.objects[b.actor].position for b in p.bodies},
            start + count - 1,
            p.gravity,
            p.floor,
        )
    if (
        not physical
        and not shot.cinema
        and not any(o.gestures for o in shot.objects.values())
    ):
        return
    base = {s.id: s for s in solids}
    motion = {t.object_id: t for t in tracks}
    for actor, obj in shot.objects.items():
        parts = {p.id: p for p in assets[obj.asset].parts}
        use_arm_ik = obj.gestures or (
            shot.cinema
            and "hip" in parts
            and any("armChain" in p.groups for p in parts.values())
        )
        if not use_arm_ik and actor not in physical:
            continue
        keys = {k: [] for k in parts}
        for f in range(start, start + count):
            pose = {}
            for k in parts:
                id = f"{actor}.{k}"
                t = (
                    motion[id]._sample(f - start + 1)
                    if id in motion
                    else base[id].transform.snapshot()
                )
                if actor in physical:
                    t.position = [
                        v + x - y
                        for v, x, y in zip(
                            t.position, physical[actor][f - 1], obj.position
                        )
                    ]
                pose[k] = t
            if use_arm_ik:
                cue = next((g for g in obj.gestures if g.start <= f <= g.end), None)
                w = cue.gain(f) if cue else 0.0
                hip = pose["hip"].position.copy()
                rot = (
                    Transform(rotation_deg=[w * cue.bend, 0.0, w * cue.turn])
                    if cue
                    else Transform()
                )
                for k, t in pose.items():
                    if {"legL", "legR", "footL", "footR", "jointL", "jointR"} & set(
                        parts[k].groups
                    ) or k.startswith(("shoe", "shin", "thigh")):
                        continue
                    rel = rot.apply(tuple(v - a for v, a in zip(t.position, hip)))
                    t.position = [a + b for a, b in zip(hip, rel)]
                    if cue:
                        t.position[2] -= w * cue.lower * obj.size
                    t.rotation_deg = [
                        a + b for a, b in zip(t.rotation_deg, rot.rotation_deg)
                    ]
                    if "tuft" in parts[k].groups and cue:
                        lag = cue.gain(f - 2) - w
                        t.rotation_deg[1] += lag * cue.turn * 0.55 + 4 * w * sin(
                            tau * f / 19
                        )
                        t.position[0] += obj.size * lag * cue.turn * 0.0012
                for side, d in [("L", -1), ("R", 1)]:
                    if not all(k + side in pose for k in ("upper", "fore", "arm")):
                        continue
                    automatic = "armChain" in parts["upper" + side].groups
                    if not automatic and not (cue and w and cue.hand == side):
                        continue
                    palm = pose["arm" + side]
                    old = palm.position
                    target = cue.target if cue and cue.hand == side else old
                    goal = tuple(a + w * (b - a) for a, b in zip(old, target))
                    root = pose["hip"].snapshot()
                    root.scale = [obj.size] * 3
                    shoulder = root.apply((d * 0.335, 0.0, 0.18))
                    pole = root.apply((d * 0.9, 0.32, -0.35))
                    upper, fore = pose["upper" + side], pose["fore" + side]
                    elbow, tip = solve_two_bone(
                        shoulder, goal, pole, upper.scale[2], fore.scale[2]
                    )
                    _segment(upper, shoulder, elbow)
                    _segment(fore, elbow, tip)
                    palm.position = list(tip)
                    for k, t in pose.items():
                        if "finger" + side in parts[k].groups:
                            t.position = [
                                v + x - y for v, x, y in zip(t.position, tip, old)
                            ]
            for k, t in pose.items():
                keys[k].append(
                    Keyframe(
                        frame=f - start + 1,
                        transform=t.snapshot(),
                    )
                )
        for k, values in keys.items():
            id = f"{actor}.{k}"
            base[id].transform = values[0].transform
            motion[id] = Track(object_id=id, keyframes=values)
    tracks[:] = list(motion.values())

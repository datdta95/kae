"""World-space pick up, carry, transfer and release for solid assemblies."""

from typing import TYPE_CHECKING
from collections.abc import Callable
from pydantic import Field
from ..animation import Keyframe, Track, smootherstep
from ..core.validation import Name, Text
from ..scene import Solid
from ..scene.geometry import Data, Transform, Vector
from .controls import Frame
from .motion_math import fall

if TYPE_CHECKING:
    from . import Take, Asset


class Grip(Data):
    drop_floor: float | None = Field(
        default=None, ge=-1e12, le=1e12, exclude_if=lambda v: v is None
    )
    bounce: float = Field(default=0, ge=0, le=1, exclude_if=lambda v: v == 0)
    prop: Name
    actor: Name
    part: Text
    start: Frame
    end: Frame
    offset: Vector = Field(default_factory=lambda: [0.0, 0.0, 0.0])
    approach: int = Field(default=0, ge=0, le=43200)


def validate_grips(shot: "Take", assets: dict[str, "Asset"]) -> None:
    ends = {}
    props = {g.prop for g in shot.grips}
    for g in sorted(shot.grips, key=lambda g: g.start):
        if (
            g.actor not in shot.objects
            or g.prop not in shot.objects
            or g.actor in props
        ):
            raise ValueError("Grip requires distinct actors and props without chains")
        if g.part not in {p.id for p in assets[shot.objects[g.actor].asset].parts}:
            raise ValueError("Unknown grip part")
        if (
            g.end > shot.frames
            or g.start + g.approach > g.end
            or g.start <= ends.get(g.prop, 0)
        ):
            raise ValueError("Invalid or overlapping grip interval")
        ends[g.prop] = g.end


def attach(
    shot: "Take",
    assets: dict[str, "Asset"],
    solids: list[Solid],
    tracks: list[Track],
    start: int,
    count: int,
    snapshot: Callable[[int], dict[str, Transform]],
) -> None:
    base = {s.id: s.transform for s in solids}
    motion = {t.object_id: t for t in tracks}

    def at(id: str, f: int) -> Transform:
        if f < start:
            return snapshot(f)[id]
        if id in motion:
            return motion[id]._sample(f - start + 1)
        return base[id]

    for name in sorted({g.prop for g in shot.grips if g.start < start + count}):
        obj = shot.objects[name]
        ids = [f"{name}.{p.id}" for p in assets[obj.asset].parts]
        keys = {k: [] for k in ids}
        grips = sorted((g for g in shot.grips if g.prop == name), key=lambda g: g.start)
        approaches = [g.approach for g in grips]
        if shot.cinema:
            for i, (previous, current) in enumerate(zip(grips, grips[1:]), start=1):
                if (
                    current.approach == 0
                    and previous.end + 1 == current.start
                    and (previous.actor, previous.part) != (current.actor, current.part)
                ):
                    approaches[i] = min(6, current.end - current.start)

        def hand(g: Grip, f: int) -> list[float]:
            t = at(f"{g.actor}.{g.part}", f).model_copy(deep=True)
            t.scale = [shot.objects[g.actor].size] * 3
            return list(t.apply(tuple(g.offset)))

        def grip_center(g: Grip, f: int) -> list[float]:
            center = hand(g, min(f, g.end))
            if g.drop_floor is not None and f > g.end:
                if center[2] < g.drop_floor:
                    raise ValueError("Release below floor")
                center[2] = g.drop_floor + fall(
                    center[2] - g.drop_floor, (f - g.end) / 24, g.bounce
                )
            return center

        grip_index = -1
        for f in range(start, start + count):
            while grip_index + 1 < len(grips) and grips[grip_index + 1].start <= f:
                grip_index += 1
            center = obj.position
            if grip_index >= 0:
                g = grips[grip_index]
                center = grip_center(g, f)
                approach = approaches[grip_index]
                if f < g.start + approach:
                    previous = (
                        grip_center(grips[grip_index - 1], g.start)
                        if grip_index > 0
                        else obj.position
                    )
                    w = smootherstep((f - g.start) / approach)
                    center = [x + (y - x) * w for x, y in zip(previous, center)]
            for id in ids:
                t = at(id, f).model_copy(deep=True)
                t.position = [
                    a + b - c for a, b, c in zip(t.position, center, obj.position)
                ]
                keys[id].append(
                    Keyframe(
                        frame=f - start + 1,
                        transform=t.snapshot(),
                    )
                )
        for k, values in keys.items():
            base[k] = values[0].transform
            motion[k] = Track(object_id=k, keyframes=values)
    for solid in solids:
        solid.transform = base[solid.id]
    tracks[:] = list(motion.values())

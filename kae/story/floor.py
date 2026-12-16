"""Extract the supporting plane from a named static platform."""

from dataclasses import dataclass
from typing import TYPE_CHECKING
from ..scene.geometry import Point, Transform

if TYPE_CHECKING:
    from . import Take, Asset


@dataclass(frozen=True)
class Floor:
    top: Point
    up: Point

    def height(self, x: float, y: float) -> float:
        a, b, c = self.top
        u, v, w = self.up
        return c - ((x - a) * u + (y - b) * v) / w

    def normal(self, x: float, y: float) -> Point:
        return self.up


def surface(shot: "Take", assets: dict[str, "Asset"]) -> Floor:
    obj = shot.objects.get(shot.floor)
    if (
        obj is None
        or obj.asset not in assets
        or shot.terrain
        or obj.controls
        or obj.plays
        or obj.expressions
        or obj.ground_anchor
        or any(g.prop == shot.floor for g in shot.grips)
    ):
        raise ValueError("Floor must be a static placement without a height grid")
    boxes = [p for p in assets[obj.asset].parts if p.primitive == "box"]
    if len(boxes) != 1:
        raise ValueError("Floor needs exactly one box")
    t = boxes[0].transform
    up = Transform(rotation_deg=t.rotation_deg).apply((0.0, 0.0, 1.0))
    if up[2] < 0.1:
        raise ValueError("Floor must face up")
    top = tuple(
        a + obj.size * b for a, b in zip(obj.position, t.apply((0.0, 0.0, 0.5)))
    )
    return Floor(top, up)

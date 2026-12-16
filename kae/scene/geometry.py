"""Right-handed, Z-up geometry in metres. Face indices are zero-based."""

from math import cos, sin, radians, pi, tau
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field

type Point = tuple[float, float, float]
type Face = tuple[int, ...]
type Mesh = tuple[list[Point], list[Face]]
type Kind = Literal["box", "cylinder", "sphere"]
type Component = Annotated[float, Field(ge=-1e12, le=1e12)]
type Vector = Annotated[list[Component], Field(min_length=3, max_length=3)]
type Scale = Annotated[
    list[Annotated[float, Field(ge=1e-12, le=1e12)]], Field(min_length=3, max_length=3)
]


class Data(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", allow_inf_nan=False)


class Transform(Data):
    """Scale locally, rotate around fixed axes X, Y, Z, then translate."""

    position: Vector = Field(default_factory=lambda: [0.0, 0.0, 0.0])
    rotation_deg: Vector = Field(default_factory=lambda: [0.0, 0.0, 0.0])
    scale: Scale = Field(default_factory=lambda: [1.0, 1.0, 1.0])

    def snapshot(self) -> "Transform":
        """Copy and validate all three vectors without recursive model traversal."""
        return Transform(
            position=self.position, rotation_deg=self.rotation_deg, scale=self.scale
        )

    def apply(self, point: Point) -> Point:
        x, y, z = (p * s for p, s in zip(point, self.scale, strict=True))
        rx, ry, rz = map(radians, self.rotation_deg)
        y, z = y * cos(rx) - z * sin(rx), y * sin(rx) + z * cos(rx)
        x, z = x * cos(ry) + z * sin(ry), -x * sin(ry) + z * cos(ry)
        x, y = x * cos(rz) - y * sin(rz), x * sin(rz) + y * cos(rz)
        dx, dy, dz = self.position
        return x + dx, y + dy, z + dz


def primitive(kind: Kind) -> Mesh:
    """Generate a centred solid in a unit cube, with outward-facing polygons."""
    if kind == "box":
        ring = [(-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5)]
        vertices = [(x, y, z) for z in (-0.5, 0.5) for x, y in ring]
        return vertices, [(3, 2, 1, 0), (4, 5, 6, 7), *_sides(4, 1)]
    if kind not in ("sphere", "cylinder"):
        raise ValueError(f"Unknown primitive: {kind}")
    n = 16
    circle = [(cos(tau * i / n), sin(tau * i / n)) for i in range(n)]
    if kind == "cylinder":
        vertices = [(x / 2, y / 2, z) for z in (-0.5, 0.5) for x, y in circle]
        return vertices, [
            tuple(reversed(range(n))),
            tuple(range(n, 2 * n)),
            *_sides(n, 1),
        ]
    # Skip the poles when building rings to avoid degenerate quads.
    vertices = []
    for j in range(-3, 4):
        angle = pi * j / 8
        vertices.extend(
            (x * cos(angle) / 2, y * cos(angle) / 2, sin(angle) / 2) for x, y in circle
        )
    bottom = len(vertices)
    vertices.extend([(0.0, 0.0, -0.5), (0.0, 0.0, 0.5)])
    faces = _sides(n, 6)
    for i in range(n):
        k = (i + 1) % n
        faces.extend([(bottom, k, i), (bottom + 1, 6 * n + i, 6 * n + k)])
    return vertices, faces


def _sides(n: int, levels: int) -> list[Face]:
    """Connect adjacent rings, wrapping each seam once."""
    faces = []
    for base in range(0, n * levels, n):
        for i in range(n):
            a, b = base + i, base + (i + 1) % n
            faces.append((a, b, b + n, a + n))
    return faces

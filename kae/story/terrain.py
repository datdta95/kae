"""Sample a regular height grid in KAE world coordinates."""

from math import hypot, isfinite
from typing import Annotated

from pydantic import Field, model_validator

from ..scene.geometry import Component, Data, Point

type Row = Annotated[list[Component], Field(min_length=1)]


class Terrain(Data):
    """A rectangular grid whose rows follow +Y and columns follow +X."""

    origin: Annotated[list[Component], Field(min_length=2, max_length=2)]
    spacing: float = Field(gt=0)
    heights: Annotated[list[Row], Field(min_length=1)]

    @model_validator(mode="after")
    def rectangular(self) -> "Terrain":
        width = len(self.heights[0])
        if any(len(row) != width for row in self.heights):
            raise ValueError("Terrain height rows must have equal width")
        return self

    @staticmethod
    def _axis(position: float, count: int) -> tuple[int, int, float, bool]:
        if count == 1:
            return 0, 0, 0.0, False
        limit = count - 1
        clamped = min(limit, max(0.0, position))
        start = min(int(clamped), limit - 1)
        return start, start + 1, clamped - start, 0 <= position <= limit

    def _sample(self, x: float, y: float) -> tuple[float, float, float]:
        if not isfinite(x) or not isfinite(y):
            raise ValueError("Terrain sample coordinates must be finite")
        left, right, u, within_x = self._axis(
            (x - self.origin[0]) / self.spacing, len(self.heights[0])
        )
        bottom, top, v, within_y = self._axis(
            (y - self.origin[1]) / self.spacing, len(self.heights)
        )
        z00, z10 = self.heights[bottom][left], self.heights[bottom][right]
        z01, z11 = self.heights[top][left], self.heights[top][right]
        low = (1 - u) * z00 + u * z10
        high = (1 - u) * z01 + u * z11
        dx = (1 - v) * (z10 - z00) + v * (z11 - z01) if within_x else 0.0
        dy = (1 - u) * (z01 - z00) + u * (z11 - z10) if within_y else 0.0
        return (1 - v) * low + v * high, dx, dy

    def height(self, x: float, y: float) -> float:
        """Return the bilinearly interpolated world Z at (x, y)."""
        return self._sample(x, y)[0]

    def normal(self, x: float, y: float) -> Point:
        """Return the upward unit normal of the sampled height function."""
        _, dx, dy = self._sample(x, y)
        length = hypot(dx, dy, self.spacing)
        return -dx / length, -dy / length, self.spacing / length

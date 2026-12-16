"""Local facial controls in units relative to each tagged feature."""

from typing import Annotated
from pydantic import Field
from ..scene.geometry import Transform
from .controls import Cue

type Signed = Annotated[float, Field(ge=-1, le=1)]
TAGS = {"browL", "browR", "pupil", "cheek", "jaw", "mouth"}


class Expression(Cue):
    brow: Signed = 0.0
    frown: Signed = 0.0
    gaze_x: Signed = 0.0
    gaze_z: Signed = 0.0
    smile: Signed = 0.0
    open_jaw: float = Field(default=0, ge=0, le=1)

    def required(self) -> list[set[str]]:
        return [
            tags
            for value, tags in (
                (self.brow or self.frown, {"browL", "browR"}),
                (self.gaze_x or self.gaze_z, {"pupil"}),
                (self.smile, {"cheek", "mouth"}),
                (self.open_jaw, {"jaw", "mouth"}),
            )
            if value
        ]

    def apply(self, t: Transform, groups: set[str], frame: int, x: float) -> None:
        w = self.weight(frame)
        if not w:
            return
        if "browL" in groups or "browR" in groups:
            t.position[2] += w * self.brow * t.scale[2] * 1.4
            t.rotation_deg[1] += w * self.frown * (22 if "browL" in groups else -22)
        if "pupil" in groups:
            t.position[0] += w * self.gaze_x * t.scale[0] * 0.36
            t.position[2] += w * self.gaze_z * t.scale[2] * 0.27
        if "cheek" in groups:
            t.position[2] += w * self.smile * t.scale[2] * 0.3
            t.scale[0] *= 1 + w * self.smile * 0.13
        if "jaw" in groups:
            t.position[2] -= w * self.open_jaw * t.scale[2] * 0.22
        if "mouth" in groups:
            t.position[2] += w * self.smile * abs(x) * 0.22
            t.scale[0] *= 1 + w * self.smile * 0.25
            t.scale[2] *= 1 + w * self.open_jaw * 1.15

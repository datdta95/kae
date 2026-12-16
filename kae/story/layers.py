"""Crossfade relative actions on independent, named body layers."""

from typing import TYPE_CHECKING
from pydantic import Field
from ..animation import smootherstep
from ..core.validation import Name
from ..scene.geometry import Data, Transform

if TYPE_CHECKING:
    from . import Play


class Mix(Data):
    layer: Name
    weight: float = Field(default=1, ge=0, le=1)
    fade_in: int = Field(default=0, ge=0, le=43200)
    fade_out: int = Field(default=0, ge=0, le=43200)
    mask: list[Name] = Field(default_factory=list, max_length=64)

    def gain(self, play: "Play", frame: int) -> float:
        if not play.start <= frame <= play.end:
            return 0.0
        gain = self.weight
        for elapsed, duration in (
            (frame - play.start, self.fade_in),
            (play.end - frame, self.fade_out),
        ):
            if duration and elapsed < duration:
                gain *= smootherstep(elapsed / duration)
        return gain


def mix_layers(samples: list[tuple["Play", Transform]], frame: int) -> list[Transform]:
    result = []
    layers: dict[str, list[tuple[float, Transform]]] = {}
    for play, delta in samples:
        if play.mix is None:
            result.append(delta)
        elif gain := play.mix.gain(play, frame):
            layers.setdefault(play.mix.layer, []).append((gain, delta))
    for items in layers.values():
        mass = sum(w for w, _ in items)
        total = max(1.0, mass)
        out = Transform()
        for w, d in items:
            for i in range(3):
                out.position[i] += d.position[i] * (w / total)
                out.rotation_deg[i] += d.rotation_deg[i] * (w / total)
        for i in range(3):
            value = (
                max(0.0, 1.0 - mass) + sum(d.scale[i] * w for w, d in items)
            ) / total
            out.scale[i] = min(1e12, max(1e-12, value))
        result.append(out)
    return result

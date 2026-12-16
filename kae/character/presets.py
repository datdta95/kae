"""Deterministic, size-relative performance curves for tagged solid assemblies."""

from dataclasses import dataclass
from math import cos, pi, sin, tau
from typing import TYPE_CHECKING
from ..scene.geometry import Transform

if TYPE_CHECKING:
    from ..story import Asset, Part


@dataclass(frozen=True)
class Preset:
    frames: int
    groups: tuple[str, ...] = ()
    expression: bool = False


# One cycle includes both endpoints. The same phase samples drive kit and GLB.
PRESETS = {
    "kae-idle": Preset(49),
    "kae-hop": Preset(25),
    "kae-walk": Preset(25, ("legL", "legR")),
    "kae-run": Preset(17, ("legL", "legR")),
    "kae-flap": Preset(17, ("wingL", "wingR")),
    "kae-swish": Preset(25, ("tail",)),
    "kae-listen": Preset(37, ("head", "eye")),
    "kae-blink": Preset(7, ("eye",), True),
    "kae-happy": Preset(37, ("eye", "mouth"), True),
    "kae-sad": Preset(49, ("eye", "mouth"), True),
    "kae-surprised": Preset(25, ("eye", "mouth"), True),
    "kae-think": Preset(49, ("eye",), True),
}

type Key = tuple[float, ...]
type Clips = dict[str, dict[str, list[Key]]]


def supported(asset: "Asset") -> list[str]:
    groups = {g for part in asset.parts for g in part.groups}
    if asset.mouth:
        groups.add("mouth")
    names = [name for name, spec in PRESETS.items() if groups.issuperset(spec.groups)]
    if all({"legL", "legR"}.intersection(part.groups) for part in asset.parts):
        names.remove("kae-idle")
    return names


def _smooth(x: float) -> float:
    t = min(1.0, max(0.0, x))
    return t * t * (3 - 2 * t)


class Performance:
    """Infer anchors from declared groups, in the neutral asset's local space."""

    def __init__(self, asset: "Asset") -> None:
        self.asset = asset
        self.available = supported(asset)
        low = min(
            p.transform.position[2] - p.transform.scale[2] / 2 for p in asset.parts
        )
        high = max(
            p.transform.position[2] + p.transform.scale[2] / 2 for p in asset.parts
        )
        self.height = high - low
        self.eyes = [p for p in asset.parts if "eye" in p.groups]
        self.eye_z = {}
        for part in self.eyes:
            # Keep glints attached while eyelids close. Side-facing animals
            # may have both eyes on the same side of the X axis.
            pos = part.transform.position
            self.eye_z[part.id] = max(
                (
                    p
                    for p in self.eyes
                    if (pos[0] >= 0) == (p.transform.position[0] >= 0)
                ),
                key=lambda p: p.transform.scale[2],
            ).transform.position[2]
        self.neck = min(self.eye_z.values(), default=high) - 0.18 * self.height
        self.pivots = {}
        for group in ("wingL", "wingR", "tail", "legL", "legR"):
            parts = [p.transform for p in asset.parts if group in p.groups]
            if parts:
                self.pivots[group] = [
                    sum(t.position[i] for t in parts) / len(parts) for i in range(3)
                ]

    def affects(self, name: str, part: "Part") -> bool:
        groups = set(part.groups)
        if name in ("kae-blink", "kae-think"):
            return "eye" in groups
        if name in ("kae-listen", "kae-happy", "kae-sad", "kae-surprised"):
            return part.id == self.asset.mouth or bool(
                groups & {"head", "eye", "mouth", "trunk"}
            )
        if name in ("kae-flap", "kae-swish"):
            return bool(groups.intersection(PRESETS[name].groups))
        if name == "kae-idle":
            return not groups.intersection({"legL", "legR"})
        return True

    def sample(self, name: str, part: "Part", phase: float) -> Transform:
        """Deltas around the rest pose. Every cycle starts and ends at rest."""
        if name not in self.available:
            raise ValueError(f"Unsupported preset {name}")
        if phase <= 0 or phase >= 1:
            return Transform()
        h = self.height
        groups = part.groups
        x = part.transform.position[0]
        eye = "eye" in groups
        mouth = "mouth" in groups or part.id == self.asset.mouth
        head = eye or mouth or "head" in groups or "trunk" in groups
        t = Transform()
        wave = sin(tau * phase)
        strength = _smooth(phase * 4) * _smooth((1 - phase) * 4)
        if name == "kae-idle":
            if not ("legL" in groups or "legR" in groups):
                t.position[2] = 0.006 * h * (1 - cos(tau * phase))
        elif name == "kae-hop":
            air = min(1.0, max(0.0, (phase - 0.2) / 0.6))
            lift = 0.28 * h * 4 * air * (1 - air)
            crouch = (
                0.05
                * h
                * (sin(pi * phase / 0.2) ** 2 if phase < 0.2 or phase > 0.8 else 0.0)
            )
            t.position[2] = lift - (
                0 if "legL" in groups or "legR" in groups else crouch
            )
        elif name in ("kae-walk", "kae-run"):
            step = 1.5 if name == "kae-run" else 1.0
            side = 1 if "legL" in groups else -1 if "legR" in groups else 0
            if side:
                t.position = [
                    0.0,
                    -0.073 * h * side * wave * step,
                    0.064 * h * max(0.0, side * wave) * step,
                ]
            else:
                t.position[2] = 0.018 * h * step * wave**2
                arm = 1 if "armL" in groups else -1 if "armR" in groups else 0
                if arm:
                    t.rotation_deg[0] = arm * step * wave * 24
                    t.position[1] = arm * step * wave * 0.068 * h
                elif "tail" in groups:
                    bounce = t.position[2]
                    self._tilt(t, part, self.pivots["tail"], wave * step * 13)
                    t.position[2] += bounce
                elif head:
                    t.position[0] = wave * 0.012 * h * step
        elif name in ("kae-flap", "kae-swish"):
            for group in ("tail",) if name == "kae-swish" else ("wingL", "wingR"):
                if group in groups:
                    side = -1 if group == "wingL" else 1
                    turn = side * (
                        23 * wave if group == "tail" else 33 * (1 - cos(tau * phase))
                    )
                    pivot = self.pivots[group]
                    self._tilt(t, part, pivot, turn)
                    if group != "tail":
                        t.position[2] += 0.065 * h * (1 - cos(tau * phase))
                    break
        elif name == "kae-listen" and head:
            self._tilt(t, part, [0.0, 0.0, self.neck], -10 * strength)
        elif name == "kae-blink" and eye:
            self._eyelid(t, part, 1 - 0.93 * sin(pi * phase) ** 2)
        elif name == "kae-happy":
            if eye:
                self._eyelid(t, part, 1 - 0.38 * strength)
            if mouth:
                t.scale[0] += strength * 0.34
                t.position[2] += strength * (0.008 * h + 0.17 * abs(x))
            if head:
                t.position[2] += 0.014 * h * strength
        elif name == "kae-sad":
            if eye:
                self._eyelid(t, part, 1 - 0.25 * strength)
            if mouth:
                t.scale[0] -= 0.25 * strength
                t.position[2] -= 0.14 * abs(x) * strength
            if head:
                t.position[2] -= 0.03 * h * strength
        elif name == "kae-surprised":
            if eye:
                self._eyelid(t, part, 1 + 0.22 * strength)
            if mouth:
                t.scale[0] -= 0.35 * strength
                t.scale[2] += 0.72 * strength
            if head:
                t.position[2] += 0.025 * h * strength
        elif name == "kae-think" and eye:
            t.position = [0.012 * h * strength, 0.0, 0.018 * h * strength]
            self._eyelid(t, part, 1 - 0.17 * strength)
        return t

    def _eyelid(self, t: Transform, part: "Part", scale: float) -> None:
        t.position[2] += (part.transform.position[2] - self.eye_z[part.id]) * (
            scale - 1
        )
        t.scale[2] = scale

    @staticmethod
    def _tilt(t: Transform, part: "Part", pivot: list[float], degrees: float) -> None:
        t.rotation_deg[1] = degrees
        arm = tuple(a - b for a, b in zip(part.transform.position, pivot))
        t.position = [a - b for a, b in zip(t.apply(arm), arm)]

    def tracks(self) -> Clips:
        result = {}
        for name in self.available:
            count = PRESETS[name].frames
            tracks = {}
            for part in self.asset.parts:
                if not self.affects(name, part):
                    continue
                keys = []
                for i in range(count):
                    t = self.sample(name, part, i / (count - 1))
                    keys.append((i / 24, *t.position, *t.rotation_deg, *t.scale))
                if any(key[1:] != keys[0][1:] for key in keys[1:]):
                    tracks[part.id] = keys
            if tracks:
                result[name] = tracks
        return result

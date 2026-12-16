"""Build the two moon birds as deterministic, animated KAE primitives."""

from bisect import bisect_right
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from math import cos, isfinite, radians, sin
from typing import Protocol

FRAMES = 216

type Motion = tuple[float, float, float, float, float, float]


class Part(Protocol):
    def __call__(
        self,
        mat: str,
        x: float,
        y: float,
        z: float,
        w: float,
        d: float,
        h: float,
        angle: float = 0,
        move: Callable[[int], Motion] | None = None,
        kind: str = "sphere",
    ) -> None: ...


@dataclass(frozen=True)
class BirdStyle:
    """Absolute rest center and material IDs supplied by the caller's scene."""

    body: str
    wing: str
    position: tuple[float, float, float]
    belly: str = "cream"
    cheek: str = "pink"
    eye: str = "eye"
    highlight: str = "white"
    beak: str = "sun"


DEFAULT_STYLES = {
    -1: BirdStyle("peach", "red", (-1.33, 0, 1.09)),
    1: BirdStyle("blue", "wing", (1.33, 0, 1.09)),
}


@dataclass(frozen=True)
class Cue:
    """A 1-based pose key with world-space X/Z offsets and gaze."""

    frame: int
    x: float = 0
    z: float = 0
    look_x: float = 0
    look_z: float = 0
    emotion: str = "neutral"
    wing: float = 0


# Eye opening, cheek lift, and resting beak opening for each expression.
EXPRESSIONS = {
    "neutral": (1.0, 0.0, 0.0),
    "surprise": (1.35, 0.25, 0.48),
    "happy": (0.82, 1.0, 0.17),
    "sad": (0.68, -1.0, 0.0),
}


def smooth(frame: int, start: int, end: int) -> float:
    t = min(1, max(0, (frame - start) / (end - start)))
    return t * t * (3 - 2 * t)


def pulse(frame: int, start: int, peak: int, end: int) -> float:
    return smooth(frame, start, peak) - smooth(frame, peak, end)


def blink(frame: int, phase: int) -> float:
    return max(
        pulse(frame, center + phase - 3, center + phase, center + phase + 3)
        for center in (19, 69, 120, 188)
    )


@dataclass(frozen=True)
class Pose:
    x: float
    z: float
    jump: float
    compress: float
    wing_angle: float
    eye_open: float
    voice: float
    look_x: float = 0
    look_z: float = 0
    cheek_lift: float = 0


def pose(side: int, frame: int, voice: float) -> Pose:
    phase = 0 if side < 0 else 3
    takeoff = pulse(frame, 108, 124, 136)
    jump = pulse(frame, 124, 141, 161)
    landing = pulse(frame, 154, 161, 174)
    compress = 0.12 * takeoff + 0.15 * landing
    x = side * (-0.64 * smooth(frame, 66, 111) + 0.35 * smooth(frame, 146, 174))
    bob = 0.058 * sin(frame * 0.16 + phase)
    z = (
        bob * (1 - min(1, takeoff + landing))
        + 0.71 * jump
        - 0.22 * takeoff
        - 0.08 * landing
    )
    wing_angle = (
        (6 + 29 * jump) * sin(0.4 * frame + phase) + 20 * takeoff + 10 * landing
    )
    attention = pulse(frame, 22, 36, 54) + pulse(frame, 125, 139, 160)
    eye_open = (1 + 0.13 * attention + 0.07 * voice) * (1 - 0.91 * blink(frame, phase))
    return Pose(x, z, jump, compress, wing_angle, eye_open, voice)


def _finite(value: float) -> bool:
    try:
        return type(value) in (float, int) and isfinite(value)
    except OverflowError:
        return False


def _check_cues(cues: Mapping[int, Sequence[Cue]], duration: int) -> None:
    if not isinstance(cues, Mapping) or any(
        type(side) is not int or side not in (-1, 1) for side in cues
    ):
        raise ValueError("Bird cues are indexed by side: -1 or 1")
    for side, schedule in cues.items():
        if not isinstance(schedule, Sequence) or isinstance(schedule, (str, bytes)):
            raise ValueError(f"Bird {side} cues must be a sequence of Cue values")
        previous = 0
        for cue in schedule:
            if (
                not isinstance(cue, Cue)
                or type(cue.frame) is not int
                or not previous < cue.frame <= duration
            ):
                raise ValueError(
                    f"Bird {side} cue frames must increase within the clip"
                )
            if not all(
                _finite(v) for v in (cue.x, cue.z, cue.look_x, cue.look_z, cue.wing)
            ):
                raise ValueError(
                    f"Bird {side} cue offsets, gaze and wing must be finite"
                )
            if abs(cue.look_x) > 1 or abs(cue.look_z) > 1:
                raise ValueError(f"Bird {side} cue gaze must be within [-1, 1]")
            if not isinstance(cue.emotion, str) or cue.emotion not in EXPRESSIONS:
                raise ValueError(f"Bird {side} cue emotion is invalid")
            previous = cue.frame


def _authored_poses(
    side: int, schedule: Sequence[Cue], levels: Sequence[float]
) -> list[Pose]:
    schedule = schedule or (Cue(1),)
    keys = [cue.frame for cue in schedule]
    last = len(keys) - 1
    phase = 0 if side < 0 else 3
    poses = []
    for frame, voice in enumerate(levels, 1):
        after = bisect_right(keys, frame)
        left, right = schedule[max(0, after - 1)], schedule[min(last, after)]
        t = 0.0 if left is right else smooth(frame, left.frame, right.frame)

        def mix(a: float, b: float) -> float:
            return (1 - t) * a + t * b

        eyes, cheeks, beak = map(
            mix, EXPRESSIONS[left.emotion], EXPRESSIONS[right.emotion]
        )
        openness = (eyes + 0.07 * voice) * (
            1 - 0.91 * blink((frame - 1) % FRAMES + 1, phase)
        )
        poses.append(
            Pose(
                mix(left.x, right.x),
                mix(left.z, right.z),
                0,
                0,
                mix(left.wing, right.wing),
                openness,
                max(voice, beak),
                mix(left.look_x, right.look_x),
                mix(left.look_z, right.look_z),
                cheeks,
            )
        )
    return poses


def birds(
    part: Part,
    levels: Mapping[int, Sequence[float]],
    *,
    styles: Mapping[int, BirdStyle] | None = None,
    cues: Mapping[int, Sequence[Cue]] | None = None,
) -> None:
    """Add two birds with equal-length WAV envelopes and optional cue schedules.

    Authored schedules hold their first and last cues outside the keyed span.
    A missing or empty side schedule holds a neutral pose. Without cues, the
    original 216-frame sequence plays.
    """
    lengths = {len(channel) for channel in levels.values()}
    if (
        set(levels) != {-1, 1}
        or len(lengths) != 1
        or not all(lengths)
        or (cues is None and lengths != {FRAMES})
        or any(
            not _finite(v) or not 0 <= v <= 1
            for channel in levels.values()
            for v in channel
        )
    ):
        message = (
            "216 amplitudes" if cues is None else "equal nonempty amplitude tracks"
        )
        raise ValueError(f"Birds require {message} in [0, 1] for each of -1 and 1")
    if styles is not None and set(styles) - {-1, 1}:
        raise ValueError("Bird styles are indexed by side: -1 or 1")
    if cues is not None:
        _check_cues(cues, lengths.pop())
    for side, style in {**DEFAULT_STYLES, **(styles or {})}.items():
        if cues is None:
            poses = [
                pose(side, i, amplitude) for i, amplitude in enumerate(levels[side], 1)
            ]
        else:
            poses = _authored_poses(side, cues.get(side, ()), levels[side])
        _bird(part, side, style, poses, authored=cues is not None)


def _bird(
    part: Part, side: int, style: BirdStyle, poses: Sequence[Pose], *, authored: bool
) -> None:
    root_x, root_y, root_z = style.position

    def add(
        mat: str,
        x: float,
        y: float,
        z: float,
        w: float,
        d: float,
        h: float,
        role: str = "",
        angle: float = 0,
    ) -> None:
        def move(frame: int) -> Motion:
            p = poses[frame - 1]
            dx, dy, dz = 0.0, 0.0, -z * p.compress
            turn = 0.0
            sx, sz = 1 + 0.42 * p.compress, 1 - p.compress
            if role == "wing" or (authored and role == "far_wing"):
                # Rotate the wing about its shoulder instead of its own center.
                wing_sign = 1 if role == "wing" else -1
                turn = wing_sign * p.wing_angle
                a = radians(turn)
                arm_x, arm_z = x - wing_sign * 0.49, z - 0.24
                dx = arm_x * (cos(a) - 1) + arm_z * sin(a)
                dz += -arm_x * sin(a) + arm_z * (cos(a) - 1)
            elif role in ("eye", "pupil"):
                dz += (z - 0.155) * (p.eye_open - 1) * sz
                sz *= p.eye_open
                if role == "pupil" and authored:
                    dx += side * 0.038 * p.look_x
                    dz += 0.034 * p.look_z * min(1, p.eye_open)
            elif role == "cheek" and authored:
                dz += 0.049 * p.cheek_lift
                sx *= 1 + 0.13 * p.cheek_lift
            elif role == "upper":
                dz += 0.016 * p.voice
            elif role == "lower":
                dz -= 0.107 * p.voice
                turn = 9 * p.voice
            elif role == "mouth":
                dz -= 0.047 * p.voice
                dy = 0.043 * (1 - p.voice)
                sz *= 0.16 + 0.84 * p.voice
            elif role == "foot" and not authored:
                # Keep the foot on the rest plane through the crouch and landing.
                dz = max(-p.z, 0.13 * p.jump)
                turn = -17 * p.jump
                sx, sz = 1, 1
            return p.x + side * dx, dy, p.z + dz, side * turn, sx, sz

        part(
            mat, root_x + side * x, root_y + y, root_z + z, w, d, h, angle * side, move
        )

    add(style.wing, -0.59, 0.1, -0.075, 0.28, 0.43, 0.79, "far_wing", 18)
    add(style.body, 0, 0, 0, 1.38, 1.16, 1.46)
    add(style.belly, -0.07, -0.39, -0.19, 1.07, 0.44, 0.97)
    add(style.wing, 0.59, -0.10, -0.07, 0.39, 0.67, 0.92, "wing", -21)
    add(style.body, 0.09, 0, 0.72, 0.2, 0.24, 0.48, angle=36)
    add(style.body, 0.26, 0.01, 0.69, 0.15, 0.16, 0.35, angle=56)
    for eye in (-1, 1):
        x = -0.12 + eye * 0.246
        add(style.belly, x, -0.544, 0.155, 0.222, 0.144, 0.268, "eye")
        add(style.eye, x - 0.02, -0.606, 0.155, 0.123, 0.083, 0.190, "pupil")
        add(style.highlight, x - 0.043, -0.650, 0.204, 0.043, 0.028, 0.053, "pupil")
        add(style.cheek, -0.10 + eye * 0.39, -0.51, -0.008, 0.16, 0.067, 0.089, "cheek")
        add(style.beak, eye * 0.24, -0.12, -0.664, 0.34, 0.48, 0.16, "foot")
    add(style.eye, -0.143, -0.647, -0.016, 0.204, 0.129, 0.153, "mouth")
    add(style.beak, -0.145, -0.651, 0.014, 0.263, 0.203, 0.104, "upper")
    add(style.beak, -0.145, -0.651, -0.047, 0.212, 0.173, 0.080, "lower")

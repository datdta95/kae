"""Deterministic sphere motion against a floor and static axis-aligned boxes."""

from dataclasses import dataclass
from math import degrees, hypot, isclose, remainder, sqrt

from pydantic import Field

from ..core.validation import Text
from ..scene import Scene, Solid
from ..scene.geometry import Data, Point, Transform, Vector

_FPS = 24
_SUBSTEPS = 10
_MAX_BODIES = 16
_MAX_IMPACTS = 8
_EPS = 1e-8
_REST_SPEED = 0.35
_UP = (0.0, 0.0, 1.0)


class Body(Data):
    """A solid sphere controlled by the shot's local physics simulation."""

    target: Text
    velocity: Vector = Field(default_factory=lambda: [0.0, 0.0, 0.0])
    floor: float = Field(default=0, ge=-1e6, le=1e6)
    restitution: float = Field(default=0.6, ge=0, le=1)
    friction: float = Field(default=0.2, ge=0, le=1)
    gravity: float = Field(default=9.81, ge=0, le=50)
    obstacles: list[Text] = Field(default_factory=list, max_length=16)
    spin: bool = True


@dataclass(frozen=True)
class _Box:
    low: Point
    high: Point


@dataclass
class _State:
    position: list[float]
    velocity: list[float]
    rotation: list[float]


def _dot(a: Point | list[float], b: Point | list[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))


def _near(point: list[float], box: _Box) -> list[float]:
    """Return the offset from the nearest point on the box to this center."""
    return [
        value - max(low, min(high, value))
        for value, low, high in zip(point, box.low, box.high, strict=True)
    ]


def _box_hit(
    position: list[float], travel: Point, radius: float, box: _Box
) -> tuple[float, Point] | None:
    """Sweep a sphere along a line against the rounded box boundary."""
    cuts = {0.0, 1.0}
    for p, d, low, high in zip(position, travel, box.low, box.high, strict=True):
        if max(p, p + d) + radius < low or min(p, p + d) - radius > high:
            return None
        if d:
            for edge in (low, high):
                time = (edge - p) / d
                if 0 < time < 1:
                    cuts.add(time)
    ordered = sorted(cuts)
    # Between slab crossings the set of nearest faces is constant and the
    # squared center-to-box distance is a quadratic in the sweep fraction.
    for left, right in zip(ordered, ordered[1:]):
        middle = (left + right) / 2
        offset = []
        direction = []
        for p, d, low, high in zip(position, travel, box.low, box.high, strict=True):
            center = p + d * middle
            if center < low or center > high:
                edge = low if center < low else high
                offset.append(p + d * left - edge)
                direction.append(d)
        a = _dot(direction, direction)
        b = _dot(offset, direction)
        c = _dot(offset, offset) - radius * radius
        if not a or b >= 0:
            continue
        discriminant = b * b - a * c
        if discriminant < 0:
            continue
        delta = max(0.0, c / (-b + sqrt(discriminant)))
        if delta > right - left + _EPS:
            continue
        fraction = min(right, left + delta)
        center = [p + d * fraction for p, d in zip(position, travel, strict=True)]
        offset = _near(center, box)
        length = hypot(*offset)
        if length > _EPS:
            normal = tuple(value / length for value in offset)
            if _dot(travel, normal) < -_EPS:
                return fraction, normal
    return None


def _impact(
    position: list[float], travel: Point, radius: float, floor: float, boxes: list[_Box]
) -> tuple[float, Point] | None:
    result = None
    if travel[2] < 0 and position[2] + travel[2] <= floor + radius:
        result = (max(0.0, (floor + radius - position[2]) / travel[2]), _UP)
    for box in boxes:
        hit = _box_hit(position, travel, radius, box)
        if hit is not None and (result is None or hit[0] < result[0]):
            result = hit
    return result


def _support(
    position: list[float], radius: float, floor: float, boxes: list[_Box]
) -> float | None:
    bottom = position[2] - radius
    if abs(bottom - floor) <= _EPS * 4:
        return floor + radius
    for box in boxes:
        if abs(bottom - box.high[2]) <= _EPS * 4 and all(
            low <= value <= high
            for value, low, high in zip(
                position[:2], box.low[:2], box.high[:2], strict=True
            )
        ):
            return box.high[2] + radius
    return None


def _advance(
    state: _State, body: Body, radius: float, boxes: list[_Box], duration: float
) -> None:
    contact = None
    for _ in range(_MAX_IMPACTS):
        if duration <= _EPS:
            return
        p, v = state.position, state.velocity
        support = _support(p, radius, body.floor, boxes)
        grounded = support is not None and -_REST_SPEED <= v[2] <= 0
        acceleration = [0.0, 0.0, -body.gravity]
        if grounded:
            p[2] = support
            v[2] = 0.0
            acceleration[2] = 0.0
            speed = hypot(v[0], v[1])
            if speed:
                factor = min(1 / duration, body.friction * body.gravity / speed)
                acceleration[0] = -v[0] * factor
                acceleration[1] = -v[1] * factor
        elif contact is not None:
            # Remove gravity into an inelastic contact for the rest of this
            # substep so grazing a rounded edge does not burn the impact budget.
            inward_acceleration = min(0.0, _dot(acceleration, contact))
            for axis, n in enumerate(contact):
                acceleration[axis] -= inward_acceleration * n
        travel = tuple(
            (speed + a * duration / 2) * duration
            for speed, a in zip(v, acceleration, strict=True)
        )
        hit = _impact(p, travel, radius, body.floor, boxes)
        fraction = hit[0] if hit is not None else 1.0
        for axis, distance in enumerate(travel):
            p[axis] += fraction * distance
        elapsed = duration * fraction
        for axis, a in enumerate(acceleration):
            v[axis] += a * elapsed
        if body.spin and grounded:
            state.rotation[0] += degrees(-travel[1] * fraction / radius)
            state.rotation[1] += degrees(travel[0] * fraction / radius)
        if hit is None:
            return

        normal = hit[1]
        inward = min(0.0, _dot(v, normal))
        bounce = -inward * body.restitution
        if normal[2] >= 0.999 and -inward < _REST_SPEED:
            bounce = 0.0
        tangent = [value - inward * n for value, n in zip(v, normal, strict=True)]
        speed = hypot(*tangent)
        drag = max(0.0, 1 - body.friction * (bounce - inward) / speed) if speed else 0.0
        for axis, n in enumerate(normal):
            v[axis] = tangent[axis] * drag + n * bounce
            p[axis] += n * _EPS
        contact = normal if not bounce else None
        duration -= elapsed
    # A simultaneous corner can consume the impact budget. Pause at the
    # contact instead of advancing through a solid.
    state.velocity[:] = [0.0, 0.0, 0.0]


def _held_or_tracked(frame: dict, names: set[str]) -> bool:
    return bool(names.intersection(frame.get("transforms", {}))) or any(
        event["kind"] != "look" and event["target"] in names
        for event in frame.get("interactions", [])
    )


def _box(obj: Solid) -> _Box:
    transform = obj.transform
    if any(angle % 360 for angle in transform.rotation_deg):
        raise ValueError(f"Physics obstacle {obj.id!r} must be axis-aligned")
    return _Box(
        tuple(
            p - width / 2
            for p, width in zip(transform.position, transform.scale, strict=True)
        ),
        tuple(
            p + width / 2
            for p, width in zip(transform.position, transform.scale, strict=True)
        ),
    )


def _bake(
    body: Body, transform: Transform, boxes: list[_Box], count: int
) -> list[dict]:
    radius = transform.scale[0] / 2
    if radius < 1e-4 or any(
        not isclose(scale, 2 * radius, rel_tol=1e-9) for scale in transform.scale
    ):
        raise ValueError(
            f"Physics body {body.target!r} needs a uniformly scaled sphere"
        )
    state = _State(
        list(transform.position), list(body.velocity), list(transform.rotation_deg)
    )
    if state.position[2] < body.floor + radius - _EPS or any(
        hypot(*_near(state.position, box)) < radius - _EPS for box in boxes
    ):
        raise ValueError(f"Physics body {body.target!r} starts inside a collider")
    samples = []
    for index in range(count):
        if index:
            for _ in range(_SUBSTEPS):
                _advance(state, body, radius, boxes, 1 / (_FPS * _SUBSTEPS))
        samples.append(
            Transform(
                position=state.position.copy(),
                rotation_deg=[
                    remainder(angle, 360) if abs(angle) > 1e12 else angle
                    for angle in state.rotation
                ],
                scale=transform.scale.copy(),
            ).model_dump()
        )
    return samples


def apply_physics(scene: Scene, frames: list[dict], bodies: list[Body]) -> None:
    """Write absolute sphere transforms to a shot. Frame 1 is the authored pose."""
    if not bodies:
        return
    if not 1 <= len(frames) <= 480 or len(bodies) > _MAX_BODIES:
        raise ValueError("Physics supports up to 16 bodies and 480 shot frames")
    dynamic = {body.target for body in bodies}
    if len(dynamic) != len(bodies):
        raise ValueError("A sphere can only have one physics body")
    objects = {obj.id: obj for obj in scene.objects}
    planned = {}
    for body in bodies:
        obj = objects.get(body.target)
        if not isinstance(obj, Solid) or obj.primitive != "sphere":
            raise ValueError(f"Physics target {body.target!r} must be a solid sphere")
        if hypot(*body.velocity) > 1000:
            raise ValueError("Physics velocity exceeds 1,000 m/s")
        props = set(body.obstacles)
        if len(props) != len(body.obstacles) or props.intersection(dynamic):
            raise ValueError("Physics obstacles must be unique static objects")
        if any(_held_or_tracked(frame, props | {body.target}) for frame in frames):
            raise ValueError(
                f"Physics target {body.target!r} or its obstacle is tracked or hand-held"
            )
        boxes = []
        for identifier in sorted(props):
            obstacle = objects.get(identifier)
            if not isinstance(obstacle, Solid) or obstacle.primitive != "box":
                raise ValueError(f"Physics obstacle {identifier!r} must be a solid box")
            boxes.append(_box(obstacle))
        planned[body.target] = _bake(body, obj.transform, boxes, len(frames))
    for target, transforms in planned.items():
        for frame, transform in zip(frames, transforms, strict=True):
            frame.setdefault("transforms", {})[target] = transform

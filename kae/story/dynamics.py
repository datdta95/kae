"""Deterministic sphere dynamics for Story actors in Z-up world coordinates."""

from dataclasses import dataclass
from itertools import combinations
from math import ceil, dist, hypot, isfinite, sqrt

from pydantic import Field

from ..core.validation import Name
from ..scene.geometry import Data, Vector

_FPS = 24
_MAX_SUBSTEPS = 128
_TOLERANCE = 1e-9


class Body(Data):
    actor: Name
    radius: float = Field(ge=1e-5, le=1e6)
    mass: float = Field(default=1, ge=1e-6, le=1e6)
    velocity: Vector = Field(default_factory=lambda: [0.0, 0.0, 0.0])
    restitution: float = Field(default=0.3, ge=0, le=1)


@dataclass
class _State:
    body: Body
    position: list[float]
    velocity: list[float]


def _floor(state: _State, height: float, rest_speed: float) -> None:
    minimum = height + state.body.radius
    if state.position[2] > minimum:
        return
    state.position[2] = minimum
    if state.velocity[2] < 0:
        rebound = -state.velocity[2] * state.body.restitution
        state.velocity[2] = rebound if rebound > rest_speed else 0.0


def _pair(a: _State, b: _State) -> None:
    offset = [y - x for x, y in zip(a.position, b.position, strict=True)]
    distance = hypot(*offset)
    penetration = a.body.radius + b.body.radius - distance
    if penetration < 0:
        return
    relative = [y - x for x, y in zip(a.velocity, b.velocity, strict=True)]
    if distance:
        normal = [axis / distance for axis in offset]
    else:
        speed = hypot(*relative)
        normal = [-axis / speed for axis in relative] if speed else [1.0, 0.0, 0.0]
    inverse_a, inverse_b = 1 / a.body.mass, 1 / b.body.mass
    inverse_total = inverse_a + inverse_b
    along = sum(v * n for v, n in zip(relative, normal, strict=True))
    restitution = min(a.body.restitution, b.body.restitution)
    impulse = -(1 + restitution) * min(0.0, along) / inverse_total
    for axis, direction in enumerate(normal):
        correction = direction * penetration / inverse_total
        a.position[axis] -= correction * inverse_a
        b.position[axis] += correction * inverse_b
        a.velocity[axis] -= direction * impulse * inverse_a
        b.velocity[axis] += direction * impulse * inverse_b


def simulate(
    bodies: list[Body],
    positions: dict[str, list[float]],
    frames: int,
    gravity: float = 9.81,
    floor: float = 0.0,
) -> dict[str, list[list[float]]]:
    """Return absolute centers from frame 1 on, without mutating the inputs."""
    if type(frames) is not int or not 1 <= frames <= 43_200:
        raise ValueError("Dynamics requires 1 to 43,200 frames")
    if not isfinite(gravity) or gravity < 0 or not isfinite(floor):
        raise ValueError(
            "Dynamics requires finite nonnegative gravity and a finite floor"
        )
    if len(bodies) > 32 or len({body.actor for body in bodies}) != len(bodies):
        raise ValueError("Dynamics requires at most 32 bodies with unique actors")

    states = []
    for body in sorted(bodies, key=lambda body: body.actor):
        position = positions.get(body.actor)
        if position is None or len(position) != 3 or not all(map(isfinite, position)):
            raise ValueError(f"Invalid initial center for {body.actor!r}")
        if position[2] < floor + body.radius - _TOLERANCE:
            raise ValueError(f"Dynamics body {body.actor!r} starts below the floor")
        states.append(_State(body, list(position), list(body.velocity)))

    pairs = list(combinations(states, 2))
    for a, b in pairs:
        if dist(a.position, b.position) < a.body.radius + b.body.radius - _TOLERANCE:
            raise ValueError(
                f"Dynamics bodies {a.body.actor!r} and {b.body.actor!r} overlap at frame 1"
            )

    result = {s.body.actor: [s.position.copy()] for s in states}
    if not states:
        return result

    smallest = min(s.body.radius for s in states)
    for _ in range(1, frames):
        # Total kinetic energy bounds the speed attainable after simultaneous
        # collisions, including transfers from a heavier body to a lighter one.
        minimum_mass = min(s.body.mass for s in states)
        speed = hypot(
            *(hypot(*s.velocity) * sqrt(s.body.mass / minimum_mass) for s in states)
        )
        gravity_budget = (
            gravity / _FPS * sqrt(sum(s.body.mass for s in states) / minimum_mass)
        )
        demand = (speed + gravity_budget) / (_FPS * smallest * 0.25)
        if not isfinite(demand) or demand > _MAX_SUBSTEPS:
            raise ValueError("Dynamics speed or scale exceeds the substep budget")
        steps = max(8, ceil(demand))
        dt = 1 / (_FPS * steps)
        for _ in range(steps):
            for s in states:
                s.position[0] += s.velocity[0] * dt
                s.position[1] += s.velocity[1] * dt
                s.position[2] += (s.velocity[2] - 0.5 * gravity * dt) * dt
                s.velocity[2] -= gravity * dt
                _floor(s, floor, gravity * dt)
            # Repeat pair and floor contacts so projections against the floor
            # can be reflected in the remaining contacts in the same substep.
            for _ in range(2):
                for a, b in pairs:
                    _pair(a, b)
                for s in states:
                    _floor(s, floor, gravity * dt)
        for s in states:
            result[s.body.actor].append(s.position.copy())
    return result

"""Compile authored stage direction into frame-by-frame actor and prop poses."""

from collections import defaultdict
from math import hypot, pi, sin
from typing import Annotated, Literal, TypedDict

from pydantic import Field, field_validator, model_validator

from ..core.validation import Text, Version
from ..scene.geometry import Component, Data
from . import Frame

type Point = Annotated[list[Component], Field(min_length=2, max_length=2)]
type Duration = Annotated[int, Field(ge=1, le=480)]

HAND_REACH = 0.65
HAND_HEIGHT = 1.0
EYE_HEIGHT = 1.245


class Timed(Data):
    actor: Text
    start: Frame
    end: Frame


class Travel(Timed):
    kind: Literal["walk", "run"]
    x: Component


class Jump(Timed):
    kind: Literal["jump"]
    height: Annotated[float, Field(gt=0, le=1e12)]


class Look(Timed):
    kind: Literal["look_at"]
    target: Text


class PickUp(Timed):
    kind: Literal["pick_up"]
    prop: Text


class Transfer(Timed):
    kind: Literal["give", "receive"]
    prop: Text
    partner: Text


type Action = Annotated[
    Travel | Jump | Look | PickUp | Transfer, Field(discriminator="kind")
]


def _channel(action: Action) -> str:
    if isinstance(action, (Travel, Jump)):
        return "motion"
    return "gaze" if isinstance(action, Look) else "hands"


class Direction(Data):
    schema_version: Version
    duration_frames: Duration
    actors: dict[Text, Component]
    props: dict[Text, Point]
    actions: list[Action]

    @field_validator("actors", "props", mode="before")
    @classmethod
    def check_names(cls, value: object) -> object:
        if isinstance(value, dict):
            names = [name.strip() for name in value if isinstance(name, str)]
            if len(set(names)) != len(names):
                raise ValueError("Names must be distinct after trimming whitespace")
        return value

    @model_validator(mode="after")
    def check_actions(self) -> "Direction":
        if set(self.actors) & set(self.props):
            raise ValueError("Actor and prop names must be distinct")
        ends: dict[tuple[str, str], int] = {}
        prop_ends: dict[str, int] = {}
        held: dict[str, str] = {}
        owners: dict[str, str] = {}
        gives, receives = set(), set()
        for action in sorted(self.actions, key=lambda item: item.start):
            if action.actor not in self.actors:
                raise ValueError(f"Unknown actor {action.actor!r}")
            if not action.start <= action.end <= self.duration_frames:
                raise ValueError(
                    "Action frames must satisfy start <= end <= duration_frames"
                )
            channel = _channel(action)
            lane = action.actor, channel
            if action.start <= ends.get(lane, 0):
                raise ValueError(f"Overlapping {channel} actions for {action.actor!r}")
            ends[lane] = action.end

            if isinstance(action, Look):
                if action.target == action.actor or (
                    action.target not in self.actors and action.target not in self.props
                ):
                    raise ValueError(
                        f"Invalid look target {action.target!r} for {action.actor!r}"
                    )
            if isinstance(action, (PickUp, Transfer)) and action.prop not in self.props:
                raise ValueError(f"Unknown prop {action.prop!r}")
            if isinstance(action, Transfer):
                if action.partner == action.actor or action.partner not in self.actors:
                    raise ValueError(f"Invalid transfer partner {action.partner!r}")
                if action.kind == "receive":
                    receives.add(
                        (
                            action.partner,
                            action.actor,
                            action.prop,
                            action.start,
                            action.end,
                        )
                    )
                    continue
                gives.add(
                    (
                        action.actor,
                        action.partner,
                        action.prop,
                        action.start,
                        action.end,
                    )
                )
            if isinstance(action, (PickUp, Transfer)):
                if action.start <= prop_ends.get(action.prop, 0):
                    raise ValueError(f"Overlapping actions on prop {action.prop!r}")
                prop_ends[action.prop] = action.end
                if isinstance(action, PickUp):
                    if action.prop in owners or action.actor in held:
                        raise ValueError(
                            f"Cannot pick up {action.prop!r}: prop or actor's hands occupied"
                        )
                    owner = action.actor
                else:
                    if owners.get(action.prop) != action.actor:
                        raise ValueError(
                            f"{action.actor!r} does not own {action.prop!r}"
                        )
                    if action.partner in held:
                        raise ValueError(f"{action.partner!r} already holds a prop")
                    del held[action.actor]
                    owner = action.partner
                owners[action.prop] = owner
                held[owner] = action.prop
        if gives != receives:
            raise ValueError(
                "Every give and receive must have a matching reciprocal action"
            )
        return self


class ActorFrame(TypedDict):
    x: float
    z: float
    look_x: float
    look_z: float
    wing: float


class DirectionFrames(TypedDict):
    actors: dict[str, list[ActorFrame]]
    props: dict[str, list[list[float]]]


def _progress(index: int, action: Timed) -> float:
    elapsed = index + 1 - action.start
    return elapsed / (action.end - action.start) if action.start < action.end else 1.0


def _smooth(t: float) -> float:
    return t * t * (3 - 2 * t)


def _mix(a: float, b: float, weight: float) -> float:
    return (1 - weight) * a + weight * b


def _actor_frames(
    x: float, duration: int, actions: list[Travel | Jump]
) -> list[ActorFrame]:
    result: list[ActorFrame] = []
    for action in actions:
        while len(result) < action.start - 1:
            result.append(ActorFrame(x=x, z=0, look_x=0, look_z=0, wing=0))
        for index in range(action.start - 1, action.end):
            t = _progress(index, action)
            if isinstance(action, Travel):
                position = _mix(x, action.x, _smooth(t))
                amplitude, cadence = (0.13, 9) if action.kind == "run" else (0.055, 16)
                phase = pi * (index + 1 - action.start) / cadence
                envelope = sin(pi * t) ** 2 if action.x != x and 0 < t < 1 else 0
                z = amplitude * sin(phase) ** 2 * envelope
                wing = 12 * sin(2 * phase) * envelope
            else:
                position = x
                # A one-frame aerial cue is sampled at its apex.
                if action.start == action.end:
                    t = 0.5
                arc = 4 * t * (1 - t)
                z, wing = action.height * arc, 42 * arc
            result.append(ActorFrame(x=position, z=z, look_x=0, look_z=0, wing=wing))
        if isinstance(action, Travel):
            x = action.x
    while len(result) < duration:
        result.append(ActorFrame(x=x, z=0, look_x=0, look_z=0, wing=0))
    return result


def _side(origin: float, target: float) -> int:
    return -1 if target < origin else 1


def _hand(frame: ActorFrame, side: int) -> list[float]:
    return [frame["x"] + side * HAND_REACH, frame["z"] + HAND_HEIGHT]


def _prop_frames(
    initial: Point,
    duration: int,
    actions: list[PickUp | Transfer],
    actors: dict[str, list[ActorFrame]],
) -> list[list[float]]:
    result: list[list[float]] = []
    holder: list[ActorFrame] | None = None
    side = 1
    for action in actions:
        first = action.start - 1
        for index in range(len(result), first):
            result.append(
                initial.copy() if holder is None else _hand(holder[index], side)
            )

        if isinstance(action, PickUp):
            receiver = actors[action.actor]
            receive_side = _side(receiver[first]["x"], initial[0])
        else:
            receiver = actors[action.partner]
            receive_side = _side(receiver[first]["x"], actors[action.actor][first]["x"])

        for index in range(first, action.end):
            origin = initial if holder is None else _hand(holder[index], side)
            target = _hand(receiver[index], receive_side)
            t = _smooth(_progress(index, action))
            result.append([_mix(a, b, t) for a, b in zip(origin, target, strict=True)])
        holder, side = receiver, receive_side

    for index in range(len(result), duration):
        result.append(initial.copy() if holder is None else _hand(holder[index], side))
    return result


def compile_direction(plan: Direction) -> DirectionFrames:
    """Sample paths, ownership and gaze in 1-based frame order."""
    motions: dict[str, list[Travel | Jump]] = defaultdict(list)
    manipulations: dict[str, list[PickUp | Transfer]] = defaultdict(list)
    looks: list[Look] = []
    for action in sorted(plan.actions, key=lambda item: item.start):
        if isinstance(action, (Travel, Jump)):
            motions[action.actor].append(action)
        elif isinstance(action, Look):
            looks.append(action)
        elif isinstance(action, PickUp) or action.kind == "give":
            manipulations[action.prop].append(action)

    actors = {
        name: _actor_frames(x, plan.duration_frames, motions[name])
        for name, x in plan.actors.items()
    }
    props = {
        name: _prop_frames(point, plan.duration_frames, manipulations[name], actors)
        for name, point in plan.props.items()
    }
    for look in looks:
        for index in range(look.start - 1, look.end):
            pose = actors[look.actor][index]
            if look.target in actors:
                target = actors[look.target][index]
                x, z = target["x"], target["z"] + EYE_HEIGHT
            else:
                x, z = props[look.target][index]
            dx, dz = x - pose["x"], z - (pose["z"] + EYE_HEIGHT)
            if length := hypot(dx, dz):
                pose["look_x"], pose["look_z"] = dx / length, dz / length
    return DirectionFrames(actors=actors, props=props)

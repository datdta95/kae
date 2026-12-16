"""Deterministic transform tracks and authored character states."""

from bisect import bisect_right
from typing import Annotated, Literal

from pydantic import Field, model_validator

from kae.core.validation import Text
from .pose import PoseTrack
from .skeletal import SkeletalTrack, MAX_POINTS
from kae.scene import Actor, Scene, Transform
from kae.scene.geometry import Data

type Frame = Annotated[int, Field(ge=1)]
type Unit = Annotated[float, Field(ge=0, le=1)]
type Controls = Annotated[list[Unit], Field(min_length=2, max_length=2)]


def smootherstep(t: float) -> float:
    """Quintic easing with zero velocity and acceleration at either end."""
    return min(1.0, max(0.0, t**3 * (10 + t * (6 * t - 15))))


class Keyframe(Data):
    """An absolute transform and the curve toward the following key."""

    frame: Frame
    transform: Transform
    interpolation: Literal["linear", "bezier", "ease", "smoother"] = "linear"
    bezier: Controls | None = None

    @model_validator(mode="after")
    def check_controls(self) -> "Keyframe":
        if self.interpolation == "bezier":
            if self.bezier is None or self.bezier[0] > self.bezier[1]:
                raise ValueError("Bézier requires two ordered controls in [0, 1]")
        elif self.bezier is not None:
            raise ValueError("Bézier controls require interpolation 'bezier'")
        return self

    def _weight(self, time: float) -> float:
        if self.interpolation == "smoother":
            return smootherstep(time)
        if self.interpolation == "ease":
            return time * time * (3 - 2 * time)
        if self.bezier is not None:
            first, second = self.bezier
            rest = 1 - time
            return 3 * rest**2 * time * first + 3 * rest * time**2 * second + time**3
        return time


def _blend(first: list[float], second: list[float], weight: float) -> list[float]:
    return [
        # Bound roundoff so a mathematically valid scale remains valid.
        min(max(a, b), max(min(a, b), a + weight * (b - a)))
        for a, b in zip(first, second, strict=True)
    ]


class Track(Data):
    """An ordered sequence of whole-object transforms."""

    object_id: Text
    keyframes: list[Keyframe] = Field(min_length=1)

    @model_validator(mode="after")
    def check_order(self) -> "Track":
        if any(a.frame >= b.frame for a, b in zip(self.keyframes, self.keyframes[1:])):
            raise ValueError("Keyframes must be in strictly increasing frame order")
        return self

    def _sample(self, frame: int) -> Transform:
        keys = self.keyframes
        after = bisect_right(keys, frame, key=lambda key: key.frame)
        if after == 0:
            return keys[0].transform.model_copy(deep=True)
        left = keys[after - 1]
        if after == len(keys) or frame == left.frame:
            return left.transform.model_copy(deep=True)
        right = keys[after]
        weight = left._weight((frame - left.frame) / (right.frame - left.frame))
        a, b = left.transform, right.transform
        return Transform(
            position=_blend(a.position, b.position, weight),
            rotation_deg=_blend(a.rotation_deg, b.rotation_deg, weight),
            scale=_blend(a.scale, b.scale, weight),
        )


class Transition(Data):
    """At the given frame, change a character from one named state to another."""

    frame: Annotated[int, Field(ge=2)]
    from_state: Text
    to_state: Text


class StateMachine(Data):
    """A sequence of explicit transitions on one scene character."""

    object_id: Text
    states: list[Text] = Field(min_length=1)
    initial_state: Text
    transitions: list[Transition] = Field(default_factory=list)

    @model_validator(mode="after")
    def check_path(self) -> "StateMachine":
        available = set(self.states)
        if len(available) != len(self.states):
            raise ValueError("State names must be unique")
        if self.initial_state not in available:
            raise ValueError(f"Unknown initial state {self.initial_state!r}")
        frame, current = 1, self.initial_state
        for transition in self.transitions:
            if transition.frame <= frame:
                raise ValueError(
                    "Transitions must be in strictly increasing frame order"
                )
            if transition.from_state != current:
                raise ValueError(
                    f"Frame {transition.frame} must transition from {current!r}"
                )
            if transition.to_state not in available:
                raise ValueError(f"Unknown destination state {transition.to_state!r}")
            frame, current = transition.frame, transition.to_state
        return self

    def _sample(self, frame: int) -> str:
        after = bisect_right(self.transitions, frame, key=lambda item: item.frame)
        return self.transitions[after - 1].to_state if after else self.initial_state


class Animation(Data):
    """A frame-indexed animation clip for a specific scene."""

    schema_version: Annotated[int, Field(ge=2, le=2)]
    id: Text
    name: Text
    scene_id: Text
    fps: Annotated[int, Field(ge=1)] = 24
    duration_frames: Frame
    tracks: list[Track] = Field(default_factory=list)
    skeletal: list[SkeletalTrack] = Field(default_factory=list)
    poses: list[PoseTrack] = Field(default_factory=list)
    state_machines: list[StateMachine] = Field(default_factory=list)

    @model_validator(mode="after")
    def check_timeline(self) -> "Animation":
        if len({track.object_id for track in self.skeletal}) != len(self.skeletal):
            raise ValueError("Only one skeletal track per model")
        if any(
            t.start_frame + len(t.frames) - 1 > self.duration_frames
            for t in self.skeletal
        ):
            raise ValueError("Skeletal track exceeds duration_frames")
        if sum(t.point_count() for t in self.skeletal) > MAX_POINTS:
            raise ValueError("Animation exceeds skeletal sample budget")
        if len({track.object_id for track in self.poses}) != len(self.poses):
            raise ValueError("Only one pose track per character")
        if any(t.keys[-1].frame > self.duration_frames for t in self.poses):
            raise ValueError("Pose exceeds duration_frames")
        if len({track.object_id for track in self.tracks}) != len(self.tracks):
            raise ValueError("An object can have only one transform track")
        if len({machine.object_id for machine in self.state_machines}) != len(
            self.state_machines
        ):
            raise ValueError("An object can have only one state machine")
        for track in self.tracks:
            if track.keyframes[-1].frame > self.duration_frames:
                raise ValueError(
                    f"Last keyframe for {track.object_id!r} exceeds duration_frames"
                )
        for machine in self.state_machines:
            if (
                machine.transitions
                and machine.transitions[-1].frame > self.duration_frames
            ):
                raise ValueError(
                    f"Last transition for {machine.object_id!r} exceeds duration_frames"
                )
        return self

    def validate_scene(self, scene: Scene) -> None:
        """Check that the clip targets this scene and its declared objects."""
        if self.scene_id != scene.id:
            raise ValueError(
                f"Animation expects scene {self.scene_id!r}, got {scene.id!r}"
            )
        objects = {obj.id: obj for obj in scene.objects}
        for track in self.skeletal:
            track.validate_scene(scene)
        for track in self.poses:
            if not isinstance(objects.get(track.object_id), Actor):
                raise ValueError(f"Pose needs a character object: {track.object_id!r}")
        for track in self.tracks:
            if track.object_id not in objects:
                raise ValueError(f"Unknown track object {track.object_id!r}")
        for machine in self.state_machines:
            if not isinstance(objects.get(machine.object_id), Actor):
                raise ValueError(
                    f"State machine needs a character object: {machine.object_id!r}"
                )

    def _check_frame(self, frame: int) -> None:
        if type(frame) is not int or not 1 <= frame <= self.duration_frames:
            raise ValueError(
                f"Frame must be an integer from 1 to {self.duration_frames}"
            )

    def sample(self, frame: int) -> dict[str, Transform]:
        """Return absolute transforms for tracked objects. Hold beyond end keys."""
        self._check_frame(frame)
        return {track.object_id: track._sample(frame) for track in self.tracks}

    def states(self, frame: int) -> dict[str, str]:
        """Return the state of each bound actor at the requested frame."""
        self._check_frame(frame)
        return {
            machine.object_id: machine._sample(frame) for machine in self.state_machines
        }

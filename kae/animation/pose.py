"""Authored joint rotation and facial expression tracks."""

from bisect import bisect_right
from collections.abc import Callable
from typing import Annotated, Literal, TypedDict, get_args

from pydantic import Field, field_validator

from kae.core.validation import Text
from kae.scene.geometry import Data

Joint = Literal[
    "left_arm",
    "right_arm",
    "left_forearm",
    "right_forearm",
    "left_leg",
    "right_leg",
    "left_shin",
    "right_shin",
    "head",
    "torso",
]
_JOINTS = get_args(Joint)
_NEUTRAL = (0.0, 0.0, 0.0)

type Angle = Annotated[float, Field(ge=-180, le=180)]
type Rotation = Annotated[list[Angle], Field(min_length=3, max_length=3)]
type Expression = Annotated[float, Field(ge=0, le=1)]


class PoseSample(TypedDict):
    """Pose channels for the rig at one frame."""

    joints: dict[str, list[float]]
    blink: float
    smile: float
    mouth_open: float
    mouth_round: float


class PoseKey(Data):
    """A complete pose, with every omitted joint in its neutral rotation."""

    frame: int = Field(ge=1)
    joints: dict[Joint, Rotation]
    blink: Expression = 0.0
    smile: Expression = 0.0
    mouth_open: Expression = 0.0
    mouth_round: Expression = 0.0


def tangent(a: float, b: float) -> float:
    """Harmonic mean of adjacent angular velocities, zero at extrema."""
    return 2 * a * b / (a + b) if a * b > 0 else 0.0


class PoseTrack(Data):
    """A sequence of poses for a scene character object."""

    object_id: Text
    curve: Literal["smooth", "continuous"] = "smooth"
    face_curve: Literal["smooth", "continuous"] = "smooth"
    keys: list[PoseKey] = Field(min_length=1)

    @field_validator("keys")
    @classmethod
    def check_order(cls, keys: list[PoseKey]) -> list[PoseKey]:
        if any(left.frame >= right.frame for left, right in zip(keys, keys[1:])):
            raise ValueError("Pose keys must be in strictly increasing frame order")
        return keys

    def sample(self, frame: int) -> PoseSample:
        """Sample joint and face channels independently, holding end poses."""
        if type(frame) is not int or frame < 1:
            raise ValueError("Frame must be a positive integer")

        after = bisect_right(self.keys, frame, key=lambda key: key.frame)
        left = self.keys[max(0, after - 1)]
        right = self.keys[min(after, len(self.keys) - 1)]
        time = (
            (frame - left.frame) / (right.frame - left.frame)
            if left is not right
            else 0.0
        )
        weight = time * time * (3 - 2 * time)

        def blend(get: Callable[[PoseKey], float], curve: str) -> float:
            a, b = get(left), get(right)
            value = a + weight * (b - a)
            if curve == "continuous" and time:
                # Shared Hermite tangents pass through non-extreme keys.
                span = right.frame - left.frame
                slope = (b - a) / span
                v0 = v1 = 0.0
                if after >= 2:
                    prev = self.keys[after - 2]
                    v0 = tangent((a - get(prev)) / (left.frame - prev.frame), slope)
                if after + 1 < len(self.keys):
                    nxt = self.keys[after + 1]
                    v1 = tangent(slope, (get(nxt) - b) / (nxt.frame - right.frame))
                value += span * time * (1 - time) * ((1 - time) * v0 - time * v1)
            return max(min(a, b), min(max(a, b), value))

        joints = {
            joint: [
                blend(
                    lambda key, j=joint, i=axis: key.joints.get(j, _NEUTRAL)[i],
                    self.curve,
                )
                for axis in range(3)
            ]
            for joint in _JOINTS
        }
        return {
            "joints": joints,
            "blink": blend(lambda k: k.blink, self.face_curve),
            "smile": blend(lambda k: k.smile, self.face_curve),
            "mouth_open": blend(lambda k: k.mouth_open, self.face_curve),
            "mouth_round": blend(lambda k: k.mouth_round, self.face_curve),
        }

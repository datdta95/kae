"""Compile reusable body and face clips into deterministic scene animation."""

from bisect import bisect_right
from itertools import chain
from typing import Annotated

from pydantic import Field, model_validator

from kae.animation import Animation, Frame
from kae.animation.pose import Expression as Weight
from kae.animation.pose import Joint, PoseKey, PoseTrack, Rotation
from kae.core.validation import Text
from kae.scene import Actor, Scene
from kae.scene.geometry import Data

MAX_BAKED_POSE_KEYS = 24_000


class _Document(Data):
    schema_version: Annotated[int, Field(ge=1, le=1)]
    id: Text
    name: Text


class _Key(Data):
    frame: Frame


class ActionKey(_Key):
    joints: dict[Joint, Rotation]


class ExpressionKey(_Key):
    blink: Weight = 0.0
    smile: Weight = 0.0
    mouth_open: Weight = Field(default=0.0, exclude_if=lambda value: value == 0)
    mouth_round: Weight = Field(default=0.0, exclude_if=lambda value: value == 0)


class _Clip[K: _Key](_Document):
    duration_frames: Frame
    keys: list[K] = Field(min_length=1)

    @model_validator(mode="after")
    def check_timeline(self) -> "_Clip[K]":
        if any(
            left.frame >= right.frame for left, right in zip(self.keys, self.keys[1:])
        ):
            raise ValueError("Clip keys must be in strictly increasing frame order")
        if self.keys[-1].frame > self.duration_frames:
            raise ValueError("Last clip key exceeds duration_frames")
        return self


class Action(_Clip[ActionKey]):
    """Reusable joint rotations authored in clip-local frames."""


class Expression(_Clip[ExpressionKey]):
    """Reusable eye and mouth weights authored in clip-local frames."""


class Binding(Data):
    """Run both clips from their first frame in an inclusive actor window."""

    object_id: Text
    action: Text
    expression: Text
    start_frame: Frame = 1
    duration_frames: Frame

    @property
    def end_frame(self) -> int:
        return self.start_frame + self.duration_frames - 1


class Performance(_Document):
    """Bind named library clips to scene actor instances and frame windows."""

    scene_id: Text
    fps: Frame = 24
    duration_frames: Frame
    bindings: list[Binding] = Field(min_length=1)

    @model_validator(mode="after")
    def check_bindings(self) -> "Performance":
        if len({binding.object_id for binding in self.bindings}) != len(self.bindings):
            raise ValueError("Only one performance binding is allowed per object")
        for binding in self.bindings:
            if binding.end_frame > self.duration_frames:
                raise ValueError(
                    f"Binding for {binding.object_id!r} exceeds duration_frames"
                )
        return self


def _resolve[T: _Document](
    library: dict[str, T], identifier: str, kind: type[T], object_id: str
) -> T:
    clip = library.get(identifier)
    if clip is None:
        raise ValueError(
            f"Unknown {kind.__name__.lower()} {identifier!r} for {object_id!r}"
        )
    if not isinstance(clip, kind) or clip.id != identifier:
        raise ValueError(
            f"Invalid {kind.__name__.lower()} {identifier!r} for {object_id!r}"
        )
    return clip


def _source_prefix[K: _Key](keys: list[K], last_sample: int) -> list[K]:
    """Return keys in range and the next key if needed for interpolation."""
    after = bisect_right(keys, last_sample, key=lambda key: key.frame)
    return keys[: after + 1]


def _bake(
    binding: Binding,
    action: Action,
    expression: Expression,
    duration: int,
    active_count: int,
) -> PoseTrack:
    object_id = binding.object_id
    body = PoseTrack(
        object_id=object_id,
        keys=[
            PoseKey(frame=key.frame, joints=key.joints)
            for key in _source_prefix(action.keys, binding.duration_frames)
        ],
    )
    face = PoseTrack(
        object_id=object_id,
        keys=[
            PoseKey(joints={}, **key.model_dump())
            for key in _source_prefix(expression.keys, binding.duration_frames)
        ],
    )
    keys: list[PoseKey] = []
    if binding.start_frame > 1:
        keys.append(PoseKey(frame=binding.start_frame - 1, joints={}))

    # Integer frame values must preserve each source's own curve even when
    # the body and face use different key times. Constant tails need one key.
    active_frames = range(1, active_count + 1)
    held_tail = (
        (binding.duration_frames,) if active_count < binding.duration_frames else ()
    )
    for local_frame in chain(active_frames, held_tail):
        body_sample = body.sample(local_frame)
        face_sample = face.sample(local_frame)
        keys.append(
            PoseKey(
                frame=binding.start_frame + local_frame - 1,
                joints={
                    joint: angles
                    for joint, angles in body_sample["joints"].items()
                    if any(angles)
                },
                blink=face_sample["blink"],
                smile=face_sample["smile"],
                mouth_open=face_sample["mouth_open"],
                mouth_round=face_sample["mouth_round"],
            )
        )
    if binding.end_frame < duration:
        keys.append(PoseKey(frame=binding.end_frame + 1, joints={}))
    return PoseTrack(object_id=object_id, keys=keys)


def compile_animation(
    plan: Performance,
    scene: Scene,
    actions: dict[str, Action],
    expressions: dict[str, Expression],
) -> Animation:
    """Bake library clips into a v2 Animation within the aggregate key budget."""
    if plan.scene_id != scene.id:
        raise ValueError(
            f"Performance expects scene {plan.scene_id!r}, got {scene.id!r}"
        )
    actor_ids = {obj.id for obj in scene.objects if isinstance(obj, Actor)}
    resolved = []
    total_keys = 0
    for binding in plan.bindings:
        if binding.object_id not in actor_ids:
            raise ValueError(f"Binding needs a character object: {binding.object_id!r}")
        action = _resolve(actions, binding.action, Action, binding.object_id)
        expression = _resolve(
            expressions, binding.expression, Expression, binding.object_id
        )
        last_local_key = max(action.keys[-1].frame, expression.keys[-1].frame)
        active_count = min(last_local_key, binding.duration_frames)
        total_keys += (
            active_count
            + (active_count < binding.duration_frames)
            + (binding.start_frame > 1)
            + (binding.end_frame < plan.duration_frames)
        )
        if total_keys > MAX_BAKED_POSE_KEYS:
            raise ValueError(
                f"Performance exceeds the limit of {MAX_BAKED_POSE_KEYS:,} baked pose keys"
            )
        resolved.append((binding, action, expression, active_count))
    animation = Animation(
        schema_version=2,
        id=plan.id,
        name=plan.name,
        scene_id=plan.scene_id,
        fps=plan.fps,
        duration_frames=plan.duration_frames,
        poses=[
            _bake(binding, action, face, plan.duration_frames, active_count)
            for binding, action, face, active_count in resolved
        ],
    )
    animation.validate_scene(scene)
    return animation

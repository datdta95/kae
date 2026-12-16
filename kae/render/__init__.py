"""Preview settings and renderer-independent object descriptions."""

from dataclasses import asdict
from math import dist, hypot
from typing import Annotated, Literal

from pydantic import Field, model_validator

from ..character import Character
from .rig import rig
from ..animation import Animation, smootherstep
from ..animation.skeletal import MAX_POINTS
from ..scene import Scene, Solid, ModelInstance
from ..scene.geometry import Data, Vector

type RGB = Annotated[
    list[Annotated[float, Field(ge=0, le=1)]], Field(min_length=3, max_length=3)
]


class Aimed(Data):
    position: Vector
    target: Vector

    @model_validator(mode="after")
    def direction(self) -> "Aimed":
        if self.position == self.target:
            raise ValueError("Target must differ from position")
        return self


class Camera(Aimed):
    lens_mm: float = Field(ge=10, le=250)

    def unit_direction(self) -> list[float]:
        vector = [b - a for a, b in zip(self.position, self.target, strict=True)]
        length = hypot(*vector)
        return [v / length for v in vector]


class Light(Aimed):
    power: float = Field(gt=0, le=100000)
    size: float = Field(gt=0, le=100)
    color: RGB


class CameraKey(Camera):
    frame: int = Field(ge=2)
    transition: Literal["smooth", "linear", "cut", "smoother"] = "smooth"


class Directed(Data):
    camera: Camera
    camera_keys: list[CameraKey] = Field(default_factory=list, max_length=1200)

    @model_validator(mode="after")
    def order(self) -> "Directed":
        if any(
            a.frame >= b.frame for a, b in zip(self.camera_keys, self.camera_keys[1:])
        ):
            raise ValueError("Camera keys must increase strictly")
        # With linear or smoothstep interpolation, opposing directions
        # necessarily pass through a zero-length view vector.
        previous = self.camera
        for key in self.camera_keys:
            if (
                key.transition != "cut"
                and dist(previous.unit_direction(), [-v for v in key.unit_direction()])
                < 1e-10
            ):
                raise ValueError(
                    "Camera crosses its target. Use a cut or an intermediate key"
                )
            previous = key
        return self

    def camera_at(self, frame: float, duration: int) -> dict:
        """Sample in source frames, including fractional movie times."""
        if not self.camera_keys:
            return {}
        if self.camera_keys[-1].frame > duration:
            raise ValueError("Camera key exceeds clip duration")
        left, start = self.camera, 1
        for right in self.camera_keys:
            if frame < right.frame:
                t = (frame - start) / (right.frame - start)
                if right.transition == "cut":
                    t = 0
                elif right.transition == "smoother":
                    t = smootherstep(t)
                elif right.transition == "smooth":
                    t = t * t * (3 - 2 * t)

                def mix(a: float, b: float) -> float:
                    return a + (b - a) * t

                left = Camera(
                    position=list(map(mix, left.position, right.position)),
                    target=list(map(mix, left.target, right.target)),
                    lens_mm=mix(left.lens_mm, right.lens_mm),
                )
                break
            left, start = right, right.frame
        return {"camera": left.model_dump(include=set(Camera.model_fields))}


class Cycles(Data):
    device: Literal["cpu", "auto", "cuda"] = "cpu"
    samples: int = Field(ge=1, le=64)
    lights: list[Light] = Field(min_length=1, max_length=8)


class Preview(Directed, Cycles):
    background: RGB
    resolution: list[int] = Field(min_length=2, max_length=2)

    @model_validator(mode="after")
    def preview_size(self) -> "Preview":
        if self.resolution not in ([640, 360], [1280, 720]):
            raise ValueError("Use 640x360 or 1280x720")
        return self


def objects(
    scene: Scene,
    characters: dict[str, Character],
    animated: frozenset[str] = frozenset(),
) -> list[dict]:
    """Keep authored object transforms separate from local part geometry."""
    materials = {m.id: m for m in scene.materials}
    result = []
    for obj in scene.objects:
        bones = {}
        if isinstance(obj, Solid):
            parts = [
                {
                    **materials[obj.material_id].model_dump(),
                    "id": obj.id,
                    "primitive": obj.primitive,
                    "position": [0, 0, 0],
                    "size": [1, 1, 1],
                }
            ]
        elif isinstance(obj, ModelInstance):
            parts = [
                {"primitive": "mesh", **m.model_dump()}
                for m in obj.visible(scene.models[obj.model_id])
            ]
        elif obj.id in animated:
            bones, parts = rig(characters[obj.character_id])
        else:
            parts = [asdict(part) for part in characters[obj.character_id].appearance()]
        result.append(
            {
                "id": obj.id,
                "transform": obj.transform.model_dump(),
                "parts": parts,
                "bones": bones,
            }
        )
    return result


def _channels(clip: Animation, frame: int) -> dict:
    """Evaluate a clip without relying on Blender interpolation."""
    return {
        "number": frame,
        "transforms": {k: v.model_dump() for k, v in clip.sample(frame).items()},
        "states": clip.states(frame),
        "poses": {t.object_id: t.sample(frame) for t in clip.poses},
    }


def sample(clip: Animation, frame: int) -> dict:
    data = _channels(clip, frame)
    if clip.skeletal:
        data["skeletal"] = {t.object_id: t.summary(frame) for t in clip.skeletal}
    return data


def render_frame(clip: Animation, tick: int, step: int = 1) -> dict:
    data = _channels(clip, tick)
    if clip.skeletal:
        data["deformations"] = {
            t.object_id: t.vertices(tick, step) for t in clip.skeletal
        }
    return data


def check_render_budget(clip: Animation, ticks: range, step: int = 1) -> None:
    """Include held samples and output-rate expansion in the packet budget."""
    total = 0
    for track in clip.skeletal:
        active = sum(tick > (track.start_frame - 1) * step for tick in ticks)
        total += active * sum(track.counts.values())
    if total > MAX_POINTS:
        raise ValueError(
            f"Render exceeds {MAX_POINTS} vertex samples at output fps. Shorten the clip or hide meshes"
        )


def packet(
    scene: Scene,
    characters: dict[str, Character],
    clip: Animation,
    settings: Preview,
    seed: int,
    frame: int | None = None,
) -> dict:
    """Build a bounded, data-only sequence of one-based frame samples."""
    clip.validate_scene(scene)
    if clip.fps > 60 or (frame is None and clip.duration_frames > 20 * clip.fps):
        raise ValueError(
            "Preview supports up to 60 fps and 20 seconds. Choose one frame for longer clips."
        )
    indices = (
        range(frame, frame + 1)
        if frame is not None
        else range(1, clip.duration_frames + 1)
    )
    check_render_budget(clip, indices)
    return {
        "objects": objects(
            scene, characters, frozenset(t.object_id for t in clip.poses)
        ),
        "device": settings.device,
        "settings": settings.model_dump(exclude={"camera_keys", "device"}),
        "frames": [
            render_frame(clip, i) | settings.camera_at(i, clip.duration_frames)
            for i in indices
        ],
        "fps": clip.fps,
        "seed": seed,
    }

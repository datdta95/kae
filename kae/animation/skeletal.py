"""Validated, portable vertex samples for an imported model instance."""

from array import array
from base64 import b64decode, b64encode
from hashlib import sha256
import sys

from pydantic import Field, model_validator

from ..core.validation import Text
from .sequence import Sequence
from ..scene import ModelInstance, Scene
from ..scene.geometry import Data
from ..scene.model import Digest, Mesh, Provenance

MAX_POINTS = 2_000_000


def geometry_digest(meshes: list[Mesh]) -> str:
    """Pin mesh names, rest vertices and face indices in their stored order."""
    digest = sha256()
    for mesh in meshes:
        digest.update(
            mesh.model_dump_json(include={"name", "vertices", "faces"}).encode()
        )
    return digest.hexdigest()


def unpack(payload: str) -> array:
    points = array("f")
    points.frombytes(b64decode(payload, validate=True))
    if sys.byteorder != "little":
        points.byteswap()
    return points


def pack(points: array) -> str:
    if sys.byteorder != "little":
        points.byteswap()
    return b64encode(points).decode("ascii")


class SkeletalTrack(Data):
    object_id: Text
    model_sha256: Digest
    geometry_sha256: Digest
    action: Text
    start_frame: int = Field(ge=1)
    loop: bool
    sequence: Sequence | None = None
    ground: bool = False
    plant: bool = False
    donor: Provenance | None = None
    donor_sha256: Digest | None = None
    mapping: dict[Text, Text] = Field(default_factory=dict)
    resolved_mapping: dict[Text, Text] = Field(default_factory=dict)
    mapped_bones: list[Text]
    warnings: list[Text]
    counts: dict[Text, int] = Field(min_length=1)
    frames: list[dict[Text, str]] = Field(min_length=1, max_length=1200)

    @model_validator(mode="after")
    def validate_frames(self) -> "SkeletalTrack":
        if self.sequence and (
            self.sequence.duration != len(self.frames)
            or self.action != self.sequence.segments[0].action
            or self.loop
        ):
            raise ValueError("Sequence does not match the baked motion")
        if (self.donor is None) != (self.donor_sha256 is None):
            raise ValueError("Missing donor provenance or digest")
        if self.donor is None and (
            self.mapping or self.resolved_mapping or self.mapped_bones
        ):
            raise ValueError("Bone mapping requires donor provenance")
        if self.resolved_mapping and (
            sorted(self.resolved_mapping.values()) != self.mapped_bones
            or len(set(self.mapped_bones)) != len(self.mapped_bones)
            or (self.mapping and self.resolved_mapping != self.mapping)
        ):
            raise ValueError("Resolved mapping does not match the baked bones")
        if min(self.counts.values()) < 1 or self.point_count() > MAX_POINTS:
            raise ValueError("Invalid vertex count or animation exceeds sample budget")
        for frame in self.frames:
            if frame.keys() != self.counts.keys():
                raise ValueError("Incomplete skeletal frame")
            for name, payload in frame.items():
                if len(payload) != 16 * self.counts[name]:
                    raise ValueError("Wrong sample byte count")
                points = unpack(payload)
                if len(points) != 3 * self.counts[name] or not all(
                    -1e12 <= v <= 1e12 for v in points
                ):
                    raise ValueError("Invalid vertex sample")
        return self

    def point_count(self) -> int:
        return sum(self.counts.values()) * len(self.frames)

    def validate_scene(self, scene: Scene) -> None:
        obj = next((o for o in scene.objects if o.id == self.object_id), None)
        if not isinstance(obj, ModelInstance):
            raise ValueError(f"Skeletal motion requires a model: {self.object_id}")
        target = scene.models[obj.model_id]
        if self.geometry_sha256 != geometry_digest(obj.visible(target)):
            raise ValueError("Skeletal mesh data or vertex order changed")
        if self.model_sha256 != target.source_sha256 or self.counts != {
            m.name: len(m.vertices) for m in obj.visible(target)
        }:
            raise ValueError("Model geometry does not match the skeletal track")
        actions = (
            [s.action for s in self.sequence.segments]
            if self.sequence
            else [self.action]
        )
        if self.donor is None and not set(actions).issubset(target.geometry.actions):
            raise ValueError("Unknown model action")
        if not set(self.mapped_bones).issubset(target.geometry.bones):
            raise ValueError("Unknown mapped model bone")

    def summary(self, frame: int) -> dict:
        index = min(frame - self.start_frame, len(self.frames) - 1)
        result = {
            "action": self.action,
            "sample": max(0, index + 1),
            "donor": self.donor.id if self.donor else None,
        }
        if self.sequence:
            result["sequence"] = self.sequence.id
            result["action"] = None
            for s in self.sequence.schedule():
                local = index + 1 - s["start"]
                if 0 <= local < s["count"]:
                    if local < s["blend"]:
                        t = (local + 1) / (s["blend"] + 1)
                        result["transition"] = {
                            "from": result["action"],
                            "weight": t * t * (3 - 2 * t),
                        }
                    result["action"] = s["action"]
        if index >= 0:
            data = self.frames[index]
            result["sha256"] = sha256(
                "".join(data[k] for k in sorted(data)).encode()
            ).hexdigest()
        return result

    def vertices(self, tick: int, step: int) -> dict[str, str]:
        index, rem = divmod(tick - 1, step)
        index -= self.start_frame - 1
        if index < 0:
            return {}
        if index >= len(self.frames) - 1:
            return self.frames[-1].copy()
        left = self.frames[index]
        if not rem:
            return left.copy()
        weight = rem / step
        right = self.frames[index + 1]
        return {
            name: pack(
                array(
                    "f",
                    (
                        a + (b - a) * weight
                        for a, b in zip(unpack(value), unpack(right[name]), strict=True)
                    ),
                )
            )
            for name, value in left.items()
        }

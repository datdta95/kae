"""Reusable assemblies and relative performance cues, independent of the renderer."""

from typing import Annotated
from pydantic import Field, model_validator
from ..core.validation import Name, Text, Version
from ..scene import Material, Solid
from ..scene.geometry import Data, Transform, Vector
from ..render.movie import MovieRequest
from ..render.timeline import Phoneme
from ..character.presets import supported
from .controls import Constraints

type Tick = Annotated[int, Field(ge=1, le=43200)]


class Part(Solid):
    groups: list[Name] = Field(default_factory=list)


class Asset(Data):
    parts: list[Part] = Field(min_length=1)
    mouth: Name | None = None


class Point(Transform):
    at: float = Field(ge=0, le=1)


class Action(Data):
    group: Name | None = None
    keys: list[Point] = Field(min_length=2, max_length=480)

    @model_validator(mode="after")
    def order(self) -> "Action":
        if (
            self.keys[0].at != 0
            or self.keys[-1].at != 1
            or any(a.at >= b.at for a, b in zip(self.keys, self.keys[1:]))
        ):
            raise ValueError("Action keys must increase from 0 to 1")
        return self


class Play(Data):
    action: Name
    start: Tick = 1
    end: Tick
    repeat: int = Field(default=1, ge=1, le=480)


class Placement(Data):
    asset: Name
    position: Vector = Field(default_factory=lambda: [0.0, 0.0, 0.0])
    size: float = Field(gt=0, le=1000, default=1.0)
    controls: Constraints | None = Field(default=None, exclude_if=lambda v: v is None)
    plays: list[Play] = Field(default_factory=list, max_length=64)


class Line(Data):
    speaker: Text
    actor: Name | None = None
    text: Text
    start: Tick
    end: Tick
    phonemes: list[Phoneme] = Field(default_factory=list, max_length=4096)


class Take(Data):
    id: Name
    frames: Tick
    objects: dict[Name, Placement] = Field(min_length=1)
    movie: MovieRequest
    dialogue: list[Line] = Field(default_factory=list)


class Kit(Data):
    schema_version: Version
    id: Name = Field(max_length=64)
    materials: list[Material]
    assets: dict[Name, Asset]
    actions: dict[Name, Action] = Field(default_factory=dict)
    name: Text

    @model_validator(mode="after")
    def validate_parts(self) -> "Kit":
        colors = {m.id for m in self.materials}
        if len(colors) != len(self.materials):
            raise ValueError("Duplicate material")
        for name, asset in self.assets.items():
            ids = {p.id for p in asset.parts}
            if (
                len(ids) != len(asset.parts)
                or (asset.mouth and asset.mouth not in ids)
                or any(p.material_id not in colors for p in asset.parts)
            ):
                raise ValueError(f"Invalid part, mouth or material in {name}")
        return self


class Script(Data):
    schema_version: Version
    id: Name = Field(max_length=64)
    shots: list[Take] = Field(min_length=1, max_length=240)
    soundtrack: Text | None = None


class Story(Script):
    materials: list[Material]
    assets: dict[Name, Asset]
    actions: dict[Name, Action] = Field(default_factory=dict)

    @model_validator(mode="after")
    def references(self) -> "Story":
        Kit(
            schema_version=1,
            id=self.id,
            name=self.id,
            materials=self.materials,
            assets=self.assets,
            actions=self.actions,
        )
        if len({s.id for s in self.shots}) != len(self.shots):
            raise ValueError("Duplicate shot")
        if (
            sum(s.frames for s in self.shots) > 43200
            or sum((s.frames + 479) // 480 for s in self.shots) > 240
        ):
            raise ValueError("Story exceeds film duration or job budget")
        for s in self.shots:
            s.movie.camera_at(1, s.frames)
            for key, obj in s.objects.items():
                if obj.asset not in self.assets:
                    raise ValueError(f"{s.id}: missing asset {obj.asset}")
                parts = self.assets[obj.asset].parts
                if obj.controls:
                    obj.controls.check(s, key, self.assets[obj.asset])
                for p in obj.plays:
                    if not p.start < p.end <= s.frames:
                        raise ValueError(f"{s.id}/{key}: invalid action or interval")
                    if p.action not in self.actions:
                        if p.action in supported(self.assets[obj.asset]):
                            continue
                        raise ValueError(
                            f"{s.id}/{key}: invalid action or interval ({p.action})"
                        )
                    a = self.actions[p.action]
                    if a.group and not any(a.group in part.groups for part in parts):
                        raise ValueError(f"{s.id}/{key}: unknown group {a.group}")
                    if p.repeat > 1 and a.keys[0].model_dump(exclude={"at"}) != a.keys[
                        -1
                    ].model_dump(exclude={"at"}):
                        raise ValueError("Repeated actions must close their loop")
            ends: dict[str, int] = {}
            for line in sorted(s.dialogue, key=lambda x: x.start):
                if not line.start <= line.end <= s.frames or any(
                    a.ms > b.ms for a, b in zip(line.phonemes, line.phonemes[1:])
                ):
                    raise ValueError(f"{s.id}: invalid dialogue timing")
                if line.actor:
                    obj = s.objects.get(line.actor)
                    if (
                        not obj
                        or not self.assets[obj.asset].mouth
                        or ends.get(line.actor, 0) >= line.start
                    ):
                        raise ValueError(
                            f"{s.id}: missing mouth or overlapping speech for {line.actor}"
                        )
                    ends[line.actor] = line.end
                    if not line.phonemes:
                        raise ValueError("Visible speaking parts require phoneme marks")
        return self

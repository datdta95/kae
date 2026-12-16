"""Portable, data-only snapshots of imported geometry."""

from typing import Annotated, Literal
from pydantic import Field, model_validator

from ..core.validation import Text, Version
from .geometry import Data, Vector

type Color = Annotated[
    list[Annotated[float, Field(ge=0, le=1)]], Field(min_length=3, max_length=3)
]
type Triangle = Annotated[list[int], Field(min_length=3, max_length=3)]
type Digest = Annotated[str, Field(pattern="^[0-9a-f]{64}$")]
LIMIT = 500_000


class Mesh(Data):
    name: Text
    vertices: list[Vector] = Field(min_length=3, max_length=LIMIT)
    faces: list[Triangle] = Field(min_length=1, max_length=LIMIT)
    colors: list[Color] = Field(min_length=1, max_length=32767)
    materials: list[int]
    smooth: list[bool]

    @model_validator(mode="after")
    def check_indices(self) -> "Mesh":
        if len(self.materials) != len(self.faces) or len(self.smooth) != len(
            self.faces
        ):
            raise ValueError("Each triangle requires material and smoothing data")
        if any(i < 0 or i >= len(self.colors) for i in self.materials):
            raise ValueError("Invalid material index")
        if any(
            min(f) < 0 or max(f) >= len(self.vertices) or len(set(f)) != 3
            for f in self.faces
        ):
            raise ValueError("Invalid triangle indices")
        return self


class Geometry(Data):
    meshes: list[Mesh] = Field(min_length=1)
    bones: list[Text]
    actions: list[Text]
    warnings: list[Text]

    @model_validator(mode="after")
    def check_totals(self) -> "Geometry":
        if len({m.name for m in self.meshes}) != len(self.meshes):
            raise ValueError("Duplicate mesh name")
        if (
            sum(len(m.vertices) for m in self.meshes) > LIMIT
            or sum(len(m.faces) for m in self.meshes) > LIMIT
        ):
            raise ValueError("More than 500000 vertices or triangles")
        return self


class Provenance(Data):
    schema_version: Version
    id: Text
    name: Text
    category: Literal["character", "prop", "environment"]
    source: Text
    author: Text
    license: Text
    license_url: Text


class ImportRequest(Provenance):
    file: Text
    sha256: Digest | None = None


class Model(Provenance):
    format: Literal["glb", "fbx"]
    source_sha256: Digest
    geometry: Geometry

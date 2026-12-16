"""Authored scene definitions, materials and backend-independent mesh output."""

from collections.abc import Iterator
from typing import Annotated, Literal, TYPE_CHECKING
from pydantic import Field, field_validator, model_validator

from ..core.validation import Text
from .model import Model, Mesh
from .geometry import Data, Kind, Transform, Vector, primitive

if TYPE_CHECKING:
    from ..character import Character


class Material(Data):
    """Normalized sRGB, roughness and metallic factors in the unit interval."""

    id: Text
    color: list[Annotated[float, Field(ge=0, le=1)]] = Field(min_length=3, max_length=3)
    roughness: float = Field(default=0.5, ge=0, le=1)
    metallic: float = Field(default=0, ge=0, le=1)


class Instance(Data):
    id: Text
    transform: Transform = Field(default_factory=Transform)


class Solid(Instance):
    kind: Literal["solid"]
    primitive: Kind
    material_id: Text


class Actor(Instance):
    kind: Literal["character"]
    character_id: Text


class ModelInstance(Instance):
    kind: Literal["model"]
    model_id: Text
    hide_meshes: list[Text] = Field(default_factory=list)

    def visible(self, model: Model) -> list[Mesh]:
        hidden = set(self.hide_meshes)
        meshes = [m for m in model.geometry.meshes if m.name not in hidden]
        if not meshes or hidden - {m.name for m in model.geometry.meshes}:
            raise ValueError(f"Object {self.id}: invalid or empty mesh selection")
        return meshes


class Studio(Data):
    """Workbench lighting, shadows and edge quality for movies."""

    rotation_deg: float = Field(default=0, ge=-180, le=180)
    shadow: float = Field(default=0, ge=0, le=1)
    exposure: float = Field(default=0.68, ge=-5, le=5)
    light: Literal["basic", "outdoor", "paint", "rim", "studio"] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    shadow_direction: Vector | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    cavity: Literal["off", "world", "screen", "both"] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    cavity_ridge: Annotated[float, Field(ge=0, le=2)] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    cavity_valley: Annotated[float, Field(ge=0, le=2)] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    anti_aliasing: Literal[5, 8, 11, 16, 32] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    performance: Literal["fast"] | None = Field(
        default=None,
        description="Use single-pass FXAA and disable cavity for Workbench movies.",
        exclude_if=lambda value: value is None,
    )

    @field_validator("shadow_direction")
    @classmethod
    def check_shadow_direction(cls, value: Vector | None) -> Vector | None:
        if value is not None and not any(value):
            raise ValueError("Shadow direction must be nonzero")
        return value

    @field_validator("anti_aliasing", mode="before")
    @classmethod
    def check_anti_aliasing_type(cls, value: object) -> object:
        if value is not None and type(value) is not int:
            raise ValueError("Antialiasing must be an integer sample count")
        return value


class Scene(Data):
    """A flat list of solid and character instances in world coordinates."""

    schema_version: int = Field(ge=2, le=2)
    id: Text
    name: Text
    studio: Studio | None = None
    materials: list[Material] = Field(default_factory=list)
    models: dict[Text, Model] = Field(default_factory=dict)
    objects: list[Annotated[Solid | Actor | ModelInstance, Field(discriminator="kind")]]

    @model_validator(mode="after")
    def check_references(self) -> "Scene":
        materials = {m.id for m in self.materials}
        if len(materials) != len(self.materials):
            raise ValueError("Duplicate material ID")
        if len({o.id for o in self.objects}) != len(self.objects):
            raise ValueError("Duplicate object ID")
        for key, model in self.models.items():
            if model.id != key:
                raise ValueError("Model key must match snapshot ID")
        for obj in self.objects:
            if isinstance(obj, ModelInstance) and obj.model_id not in self.models:
                raise ValueError(
                    f"Object {obj.id}: missing model snapshot {obj.model_id}"
                )
            if isinstance(obj, ModelInstance):
                obj.visible(self.models[obj.model_id])
            if isinstance(obj, Solid) and obj.material_id not in materials:
                raise ValueError(f"Object {obj.id}: unknown material {obj.material_id}")
        return self

    def meshes(self, characters: dict[str, "Character"]) -> Iterator[dict]:
        """Yield world-space meshes in authored order. One mesh per visible part."""
        materials = {m.id: m.model_dump() for m in self.materials}
        for obj in self.objects:
            if isinstance(obj, Solid):
                vertices, faces = primitive(obj.primitive)
                yield {
                    "object_id": obj.id,
                    "material": materials[obj.material_id],
                    "vertices": [obj.transform.apply(v) for v in vertices],
                    "faces": faces,
                }
                continue
            if isinstance(obj, ModelInstance):
                for m in obj.visible(self.models[obj.model_id]):
                    yield {
                        "object_id": obj.id,
                        "model_id": obj.model_id,
                        "part_id": m.name,
                        "vertices": [obj.transform.apply(v) for v in m.vertices],
                        "faces": m.faces,
                        "colors": m.colors,
                        "materials": m.materials,
                        "smooth": m.smooth,
                    }
                continue
            character = characters[obj.character_id]
            for part in character.appearance():
                local = Transform(position=list(part.position), scale=list(part.size))
                vertices, faces = primitive(part.primitive)
                yield {
                    "object_id": obj.id,
                    "part_id": part.id,
                    "character_id": character.id,
                    "material": {
                        "color": list(part.color),
                        "roughness": 0.5,
                        "metallic": 0.0,
                    },
                    "vertices": [obj.transform.apply(local.apply(v)) for v in vertices],
                    "faces": faces,
                }

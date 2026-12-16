"""Versioned Character DNA and deterministic appearance data."""

import json
from dataclasses import dataclass
from hashlib import sha256
from math import sqrt
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

from kae.core.validation import Text

Vector3 = tuple[float, float, float]
Primitive = Literal["sphere", "box"]
Color = Annotated[str, StringConstraints(pattern=r"^#[0-9a-fA-F]{6}$", to_lower=True)]
Positive = Annotated[float, Field(ge=1e-6, le=1e6, allow_inf_nan=False)]
Ratio = Annotated[float, Field(gt=0, le=1)]


def _to_tuple(value: object) -> object:
    return tuple(value) if isinstance(value, list) else value


def _unique(values: tuple[str, ...]) -> tuple[str, ...]:
    if len(set(values)) != len(values):
        raise ValueError("names must be unique")
    return values


Names = Annotated[
    tuple[Text, ...],
    BeforeValidator(_to_tuple),
    AfterValidator(_unique),
    Field(json_schema_extra={"uniqueItems": True}),
]


class _DNA(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)


class Proportions(_DNA):
    """Height in meters and body dimensions as fractions of total height."""

    height: Positive
    head_height: Ratio
    head_width: Ratio
    torso_height: Ratio
    torso_width: Ratio
    arm_length: Ratio

    @model_validator(mode="after")
    def _fits_body(self) -> "Proportions":
        if self.head_height + self.torso_height >= 1:
            raise ValueError("head_height and torso_height must leave room for legs")
        if self.arm_length > self.torso_height:
            raise ValueError("arm_length cannot exceed torso_height")
        return self


class Colors(_DNA):
    """Authored sRGB colors in #RRGGBB notation."""

    head: Color
    torso: Color
    limbs: Color
    nose: Color
    mouth: Color


class Eyes(_DNA):
    """Eye diameter and distance between eye centers relative to head size."""

    size: Ratio
    separation: Ratio
    sclera: Color
    iris: Color

    @model_validator(mode="after")
    def _fits_head(self) -> "Eyes":
        if self.separation <= self.size or self.separation + self.size >= 1:
            raise ValueError(
                "eye separation and size must leave a gap and fit the head"
            )
        return self


class FacialFeatures(_DNA):
    """Nose and mouth dimensions relative to the head. Null omits a feature."""

    nose_size: Ratio | None
    mouth_width: Ratio | None


class Personality(_DNA):
    summary: Text
    traits: Names


@dataclass(frozen=True, slots=True)
class AppearancePart:
    """A colored primitive with a center and full dimensions in meters."""

    id: str
    primitive: Primitive
    position: Vector3
    size: Vector3
    color: Vector3


def _rgb(hex_color: str) -> Vector3:
    return (
        int(hex_color[1:3], 16) / 255,
        int(hex_color[3:5], 16) / 255,
        int(hex_color[5:7], 16) / 255,
    )


class Accessory(_DNA):
    """Local geometry in metres, optionally attached to a posed joint."""

    id: Text
    primitive: Primitive
    attachment: (
        Literal[
            "torso",
            "head",
            "left_arm",
            "right_arm",
            "left_forearm",
            "right_forearm",
            "left_leg",
            "right_leg",
            "left_shin",
            "right_shin",
            "left_eye",
            "right_eye",
        ]
        | None
    ) = None
    color: Color
    position: Annotated[
        tuple[
            Annotated[float, Field(ge=-1e6, le=1e6)],
            Annotated[float, Field(ge=-1e6, le=1e6)],
            Annotated[float, Field(ge=-1e6, le=1e6)],
        ],
        BeforeValidator(_to_tuple),
    ]
    size: Annotated[tuple[Positive, Positive, Positive], BeforeValidator(_to_tuple)]


class Character(_DNA):
    """Phase 2 Character DNA. Expressions and clips name authored capabilities."""

    schema_version: Annotated[int, Field(ge=2, le=2)]
    id: Text
    name: Text
    proportions: Proportions
    colors: Colors
    eyes: Eyes
    facial_features: FacialFeatures
    personality: Personality
    expressions: Names
    animation_clips: Names
    accessories: Annotated[
        tuple[Accessory, ...], BeforeValidator(_to_tuple), Field(max_length=128)
    ] = ()

    @model_validator(mode="after")
    def _check_dimensions(self) -> "Character":
        parts = self.appearance()
        if len({part.id for part in parts}) != len(parts):
            raise ValueError("Duplicate appearance part ID")
        for part in parts:
            if any(size < 1e-12 for size in part.size):
                raise ValueError(f"Part {part.id} is too small for a mesh")
        return self

    def appearance(self) -> tuple[AppearancePart, ...]:
        """Derive a neutral pose, with Z up and the face toward negative Y."""
        p = self.proportions
        head_h = p.height * p.head_height
        head_w = p.height * p.head_width
        head_d = head_w * 0.8
        head_z = p.height - head_h / 2
        torso_h = p.height * p.torso_height
        torso_w = p.height * p.torso_width
        torso_d = torso_w * 0.65
        leg_h = p.height * (1 - p.head_height - p.torso_height)
        arm_h = p.height * p.arm_length
        limb_w = torso_w * 0.25

        parts = [
            AppearancePart(
                "head",
                "sphere",
                (0, 0, head_z),
                (head_w, head_d, head_h),
                _rgb(self.colors.head),
            ),
            AppearancePart(
                "torso",
                "box",
                (0, 0, leg_h + torso_h / 2),
                (torso_w, torso_d, torso_h),
                _rgb(self.colors.torso),
            ),
        ]
        limb_color = _rgb(self.colors.limbs)
        eye_d = min(head_w, head_h) * self.eyes.size
        eye_x = head_w * self.eyes.separation / 2
        eye_y = -head_d * sqrt(1 - self.eyes.separation**2) / 2
        iris_d = eye_d * 0.5
        for side, sign in (("left", -1), ("right", 1)):
            parts.extend(
                (
                    AppearancePart(
                        f"{side}_arm",
                        "box",
                        (sign * (torso_w + limb_w) / 2, 0, leg_h + torso_h - arm_h / 2),
                        (limb_w, torso_d * 0.75, arm_h),
                        limb_color,
                    ),
                    AppearancePart(
                        f"{side}_leg",
                        "box",
                        (sign * torso_w / 4, 0, leg_h / 2),
                        (limb_w, torso_d * 0.75, leg_h),
                        limb_color,
                    ),
                    AppearancePart(
                        f"{side}_eye",
                        "sphere",
                        (sign * eye_x, eye_y, head_z),
                        (eye_d, eye_d, eye_d),
                        _rgb(self.eyes.sclera),
                    ),
                    AppearancePart(
                        f"{side}_iris",
                        "sphere",
                        (sign * eye_x, eye_y - eye_d / 2, head_z),
                        (iris_d, iris_d / 3, iris_d),
                        _rgb(self.eyes.iris),
                    ),
                )
            )
        if self.facial_features.nose_size is not None:
            size = min(head_w, head_h) * self.facial_features.nose_size
            parts.append(
                AppearancePart(
                    "nose",
                    "sphere",
                    (0, -head_d / 2, head_z),
                    (size, size, size),
                    _rgb(self.colors.nose),
                )
            )
        if self.facial_features.mouth_width is not None:
            width = head_w * self.facial_features.mouth_width
            parts.append(
                AppearancePart(
                    "mouth",
                    "sphere",
                    (0, -head_d * sqrt(0.75) / 2, head_z - head_h / 4),
                    (width, head_d / 15, head_h / 16),
                    _rgb(self.colors.mouth),
                )
            )
        parts.extend(
            AppearancePart(a.id, a.primitive, a.position, a.size, _rgb(a.color))
            for a in self.accessories
        )
        return tuple(parts)

    def identity_signature(self) -> str:
        """Hash the character identity and visual DNA in canonical JSON."""
        visual = self.model_dump(
            mode="json",
            include={
                "schema_version",
                "id",
                "name",
                "proportions",
                "colors",
                "eyes",
                "facial_features",
            },
        )
        if self.accessories:
            visual["accessories"] = [
                a.model_dump(mode="json", exclude_none=True) for a in self.accessories
            ]
        canonical = json.dumps(
            visual, sort_keys=True, separators=(",", ":"), ensure_ascii=False
        )
        return sha256(canonical.encode("utf-8")).hexdigest()

    def validate_identity(self, reference: "Character") -> None:
        """Raise when this character differs from the approved visual identity."""
        if self.id != reference.id:
            raise ValueError(f"expected character ID {reference.id!r}, got {self.id!r}")
        if self.identity_signature() != reference.identity_signature():
            raise ValueError(f"visual identity differs for character {self.id!r}")

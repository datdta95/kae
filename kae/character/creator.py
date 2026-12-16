"""Produce editable variations of a tagged workshop rig."""

from math import cos, sin, pi
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal, Annotated
from pydantic import Field
from ..core.validation import Name, Text, Version
from ..core.project import Conflict
from ..production import directory
from ..scene.geometry import Data, Transform
from ..scene import Material
from ..story import Asset, Part, Kit

type RGB = Annotated[
    list[Annotated[float, Field(ge=0, le=1)]], Field(min_length=3, max_length=3)
]


class Design(Data):
    id: Name
    template: Name = "walker"
    ears: Literal["long", "round", "pointed"] = "round"
    coat: RGB
    outfit: RGB
    head_width: float = Field(default=1, ge=0.8, le=1.2)
    eyes: float = Field(default=1, ge=0.75, le=1.25)
    hair: int = Field(default=4, ge=0, le=16)
    fur: int = Field(default=0, ge=0, le=12)
    fabric: Literal["cloth", "metal", "leather", "wood"] = "cloth"


class Cast(Data):
    schema_version: Version
    id: Name = Field(max_length=64)
    name: Text
    cast: list[Design] = Field(min_length=1, max_length=24)


def variant(source: Asset, d: Design) -> Asset:
    a = source.model_copy(deep=True)
    index = {p.id: p for p in a.parts}
    if any(
        p.id in {"innerL", "innerR", "foreL", "foreR", "upperL", "upperR"}
        or "tuft" in p.groups
        for p in a.parts
    ):
        raise ValueError("Use the original workshop template for each new design")
    if (
        not {"hip", "visor", "shell", "armL", "armR", "earL", "earR", "eyeL", "eyeR"}
        <= index.keys()
    ):
        raise ValueError("Expected a workshop character template")
    coat, cloth = d.id + "-coat", d.id + "-fabric"

    def add(
        name: str, mat: str, pos: list, scale: list, groups: list, angle: float = 0
    ) -> None:
        a.parts.append(
            Part(
                id=name,
                kind="solid",
                primitive="sphere",
                material_id=mat,
                groups=groups,
                transform=Transform(
                    position=pos, scale=scale, rotation_deg=[0.0, angle, 0.0]
                ),
            )
        )

    a.parts = [p for p in a.parts if p.id != "light"]
    for p in a.parts:
        t = p.transform
        if p.material_id in ("blue", "plum"):
            p.material_id = cloth
        if p.id in ("shell", "jaw", "shoeL", "shoeR"):
            p.material_id = coat
        if any(g in p.groups for g in ("head", "eye", "mouth", "jaw", "cheek")):
            t.position[0] *= d.head_width
            if "eye" in p.groups:
                t.scale[0] *= d.eyes
                t.scale[2] *= d.eyes
            elif p.id in ("shell", "visor", "jaw"):
                t.scale[0] *= d.head_width
    for side, sign in (("L", -1), ("R", 1)):
        ear = index["ear" + side]
        ear.material_id = coat
        x, z, w, h, angle = {
            "long": (0.29, 2.29, 0.26, 0.84, 10),
            "round": (0.43, 2.04, 0.39, 0.41, 0),
            "pointed": (0.4, 2.13, 0.29, 0.62, 24),
        }[d.ears]
        x *= d.head_width * sign
        ear.transform = Transform(
            position=[x, 0.0, z],
            scale=[w, 0.23, h],
            rotation_deg=[0.0, angle * sign, 0.0],
        )
        add(
            "inner" + side,
            "pink",
            [x, -0.085, z],
            [w * 0.59, 0.09, h * 0.73],
            ["head", "torso"],
            angle * sign,
        )
        palm = index["arm" + side]
        palm.transform.scale = [0.17, 0.2, 0.215]
        palm.transform.position[2] = 0.96
        for prefix, z, mat in [("upper", 1.14, cloth), ("fore", 1.01, coat)]:
            add(
                prefix + side,
                mat,
                [sign * 0.47, 0.0, z],
                [0.15, 0.175, 0.335],
                ["torso", "armChain"],
            )
        a.soft["fore" + side] = "upper" + side
        for i in range(d.fur):
            u = (i + 0.5) / d.fur
            add(
                f"fur{side}{i}",
                coat,
                [
                    sign * d.head_width * (0.45 + 0.06 * sin(pi * u)),
                    -0.03,
                    1.52 + 0.29 * u,
                ],
                [0.135, 0.18, 0.22],
                ["torso", "head", "tuft"],
                sign * (28 + 22 * u),
            )
    for i in range(d.hair):
        u = (i + 0.5) / d.hair - 0.5
        add(
            f"lock{i}",
            coat,
            [0.35 * u, -0.15, 2.103 - 0.09 * abs(u)],
            [0.12, 0.15, 0.245 + 0.04 * cos(i)],
            ["head", "torso", "tuft"],
            u * 62 + 14,
        )
    return a


def create(kit: Kit, request: Cast) -> Kit:
    assets = dict(kit.assets)
    materials = list(kit.materials)
    if request.id == kit.id:
        raise ValueError("Use a new kit ID")
    for d in request.cast:
        if d.id in assets or d.template not in kit.assets:
            raise ValueError("Duplicate ID or missing template")
        rough, metal = {
            "cloth": (0.9, 0.0),
            "metal": (0.24, 0.86),
            "leather": (0.43, 0.0),
            "wood": (0.66, 0.0),
        }[d.fabric]
        materials.extend(
            [
                Material(id=d.id + "-coat", color=d.coat, roughness=0.82),
                Material(
                    id=d.id + "-fabric", color=d.outfit, roughness=rough, metallic=metal
                ),
            ]
        )
        assets[d.id] = variant(kit.assets[d.template], d)
    return Kit(
        schema_version=1,
        id=request.id,
        name=request.name,
        assets=assets,
        materials=materials,
        actions=kit.actions,
    )


def save_cast(root: Path, kit: Kit, request: Cast) -> dict:
    result = create(kit, request)
    folder = directory(directory(root / "outputs") / "kits")
    dest = folder / (result.id + ".json")
    with TemporaryDirectory(dir=folder) as tmp:
        path = Path(tmp) / "kit.json"
        path.write_text(result.model_dump_json(exclude_none=True, indent=2) + "\n")
        try:
            dest.hardlink_to(path)
        except FileExistsError as exc:
            raise Conflict("Kit file exists") from exc
    return dict(path=str(dest.relative_to(root)), assets=[d.id for d in request.cast])

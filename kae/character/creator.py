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
    layered: bool = Field(default=False, exclude_if=lambda v: not v)
    accessory: Literal["none", "scarf", "overalls"] = "none"
    face: Literal["visor", "animal"] = "visor"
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
    if d.face == "animal":
        muzzle = index["visor"]
        muzzle.material_id = d.id + "-cream"
        muzzle.transform = Transform(
            position=[0.0, -0.396, 1.588],
            scale=[0.49 * d.head_width, 0.193, 0.265],
        )
        if "mouth" in index:
            mouth = index["mouth"]
            mouth.material_id = "dark"
            mouth.transform.position = [0.0, -0.492, 1.55]
        add(
            "nose",
            "pink" if d.ears == "long" else "dark",
            [0.0, -0.493, 1.655],
            [0.105 if d.ears == "long" else 0.16, 0.078, 0.082],
            ["head", "torso"],
        )
        for part in a.parts:
            if part.id.startswith(("arm", "thigh", "shin", "digit")):
                part.material_id = coat
            if part.id.startswith(("thigh", "shin")):
                part.transform.scale[:2] = [0.225, 0.24]
            if "eye" in part.groups:
                pupil = "pupil" in part.groups
                part.transform.position[1:] = [-0.458 if pupil else -0.405, 1.772]
                part.transform.scale[1] = 0.053 if pupil else 0.136
                if pupil:
                    part.transform.scale[0] *= 1.55
                    part.transform.scale[2] *= 1.38
            if "cheek" in part.groups:
                part.transform.position[1] = -0.339
            if part.id.startswith("brow"):
                part.transform.position[1:] = [-0.354, 1.933]
    for side, sign in (("L", -1), ("R", 1)):
        if d.face == "animal":
            if "shin" + side in index and "thigh" + side in index:
                shin = index["shin" + side].transform
                add(
                    "knee" + side,
                    coat,
                    [*shin.position[:2], shin.position[2] + shin.scale[2] / 2],
                    [0.226, 0.24, 0.225],
                    ["joint" + side],
                )
            if "pupil" + side in index:
                eye = index["pupil" + side].transform
                add(
                    "spark" + side,
                    "white",
                    [eye.position[0] - 0.014 * d.eyes, -0.486, 1.797],
                    [0.037 * d.eyes, 0.018, 0.039 * d.eyes],
                    ["eye", "torso"],
                )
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
        if d.face == "animal":
            palm.transform.position[1:] = [-0.19, 0.86]
            palm.transform.scale = [0.21, 0.215, 0.238]
            for part in a.parts:
                if "finger" + side in part.groups:
                    part.transform.position[1:] = [-0.248, 0.781]
                    part.transform.scale = [0.067, 0.104, 0.118]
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
    if d.layered:
        accent = d.id + "-highlight"
        for side, sign in (("L", -1), ("R", 1)):
            for i in range(d.fur):
                u = (i + 0.5) / d.fur
                add(
                    f"down{side}{i}",
                    accent if i % 3 == 1 else coat,
                    [
                        sign * d.head_width * (0.46 + 0.06 * sin(pi * u)),
                        -0.122,
                        1.5 + 0.285 * u,
                    ],
                    [0.068, 0.104, 0.147 + 0.04 * sin(i * 2.2)],
                    ["torso", "head", "tuft"],
                    sign * (45 + 21 * u),
                )
        for i in range(d.hair):
            u = (i + 0.5) / d.hair - 0.5
            add(
                f"fringe{i}",
                accent if i % 3 == 1 else coat,
                [0.355 * u, -0.218, 2.069 - 0.06 * abs(u)],
                [0.083, 0.114, 0.176 + 0.047 * sin(i)],
                ["head", "torso", "tuft"],
                u * 65 + 27,
            )
        if d.accessory == "overalls":
            for j in range(6):
                add(
                    f"stitch{j}",
                    "gold",
                    [(j - 2.5) * 0.04, -0.331, 0.983],
                    [0.022, 0.017, 0.012],
                    ["torso"],
                )
        if d.accessory == "scarf":
            for j in range(3):
                add(
                    f"stripe{j}",
                    "gold",
                    [0.291 + 0.008 * j, -0.315, 1.119 - 0.019 * j],
                    [0.116, 0.026, 0.014],
                    ["torso", "flutter"],
                    -22,
                )
    if d.accessory != "none":
        if "collar" in index:
            index["collar"].material_id = cloth
        if d.accessory == "scarf":
            add("wrap", cloth, [0, -0.035, 1.356], [0.68, 0.57, 0.205], ["torso"])
            add(
                "knot", "gold", [0.215, -0.268, 1.325], [0.143, 0.119, 0.146], ["torso"]
            )
            add(
                "ribbon",
                cloth,
                [0.267, -0.275, 1.185],
                [0.127, 0.069, 0.30],
                ["torso", "flutter"],
                -22,
            )
            add(
                "bib",
                d.id + "-cream" if d.face == "animal" else "white",
                [0, -0.273, 1.04],
                [0.42, 0.104, 0.44],
                ["torso"],
            )
        else:
            for side, sign in (("L", -1), ("R", 1)):
                add(
                    "strap" + side,
                    "blue",
                    [sign * 0.204, -0.236, 1.22],
                    [0.11, 0.11, 0.41],
                    ["torso"],
                    sign * 12,
                )
                add(
                    "button" + side,
                    "gold",
                    [sign * 0.188, -0.289, 1.16],
                    [0.08, 0.065, 0.08],
                    ["torso"],
                )
            add("pocket", "blue", [0, -0.27, 0.99], [0.37, 0.125, 0.237], ["torso"])
            add("seam", "white", [0, -0.333, 1.035], [0.307, 0.017, 0.022], ["torso"])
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
        if d.layered:
            materials.append(
                Material(
                    id=d.id + "-highlight",
                    color=[x * 0.78 + 0.22 for x in d.coat],
                    roughness=0.94,
                )
            )
        if d.face == "animal":
            materials.append(
                Material(id=d.id + "-cream", color=[1.0, 0.895, 0.72], roughness=0.86)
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

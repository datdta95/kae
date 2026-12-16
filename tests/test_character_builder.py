import io
import json
import struct
import sys

import pytest

from kae.character.builder import build_character


@pytest.fixture
def asset() -> dict:
    return {
        "materials": [
            {"id": "red", "color": [0.02, 0.5, 1], "roughness": 0.4, "metallic": 0.2},
            {"id": "blue", "color": [0, 0, 1]},
        ],
        "parts": [
            {"kind": "solid", "id": "world", "primitive": "box", "material_id": "red"},
            {
                "kind": "solid",
                "id": "head",
                "primitive": "box",
                "material_id": "red",
                "transform": {"position": [0.5, 0, 0]},
            },
            {
                "kind": "solid",
                "id": "mouth",
                "primitive": "cylinder",
                "material_id": "blue",
                "groups": ["face"],
                "transform": {
                    "position": [2, 3, 4],
                    "rotation_deg": [90, 0, 0],
                    "scale": [2, 3, 4],
                },
            },
        ],
        "mouth": "mouth",
    }


def test_builder_preserves_part_names_materials_and_transforms(asset: dict) -> None:
    trimesh = pytest.importorskip("trimesh")
    glb = build_character(asset)
    assert build_character(asset) == glb
    magic, version, length, json_length, chunk = struct.unpack_from("<4sIII4s", glb)
    assert (magic, version, length, chunk) == (b"glTF", 2, len(glb), b"JSON")
    tree = json.loads(glb[20 : 20 + json_length])
    assert {node["name"] for node in tree["nodes"] if "mesh" in node} == {
        "world",
        "head",
        "mouth",
    }
    materials = {
        item["name"]: item["pbrMetallicRoughness"] for item in tree["materials"]
    }
    assert materials["red"]["baseColorFactor"] == pytest.approx(
        [0.0015479876161, 0.2140411404822, 1, 1]
    )
    assert materials["red"]["roughnessFactor"] == 0.4
    assert materials["red"]["metallicFactor"] == 0.2
    assert materials["blue"]["baseColorFactor"] == [0, 0, 1, 1]
    scene = trimesh.load_scene(io.BytesIO(glb), file_type="glb", process=False)
    assert scene.geometry["mouth"].bounds[0] == pytest.approx([1, 2.5, -5])
    assert scene.geometry["mouth"].bounds[1] == pytest.approx([3, 5.5, -1])
    assert all(mesh.is_volume for mesh in scene.geometry.values())


def test_builder_unions_only_parts_with_the_same_material(asset: dict) -> None:
    trimesh = pytest.importorskip("trimesh")
    pytest.importorskip("manifold3d")
    glb = build_character(asset, union=True)
    scene = trimesh.load_scene(io.BytesIO(glb), file_type="glb", process=False)
    assert set(scene.geometry) == {"red", "blue"}
    assert scene.geometry["red"].is_volume
    assert scene.geometry["red"].volume == pytest.approx(1.5)
    assert scene.geometry["blue"].is_volume


def test_builder_unions_spheres_and_cylinders(asset: dict) -> None:
    trimesh = pytest.importorskip("trimesh")
    pytest.importorskip("manifold3d")
    asset["parts"][0]["primitive"] = "sphere"
    asset["parts"][1]["primitive"] = "cylinder"
    glb = build_character(asset, union=True)
    scene = trimesh.load_scene(io.BytesIO(glb), file_type="glb", process=False)
    assert scene.geometry["red"].is_volume


@pytest.mark.parametrize(
    ("field", "value", "error"),
    [
        ("parts", [], "at least 1 item"),
        ("materials", [], "unknown material"),
        ("mouth", "absent", "Unknown mouth part"),
    ],
)
def test_builder_rejects_invalid_asset(
    field: str, value: object, error: str, asset: dict
) -> None:
    asset[field] = value
    with pytest.raises(ValueError, match=error):
        build_character(asset)


@pytest.mark.parametrize(
    ("field", "error"), [("parts", "part"), ("materials", "material")]
)
def test_builder_rejects_duplicate_ids(field: str, error: str, asset: dict) -> None:
    asset[field].append(asset[field][0])
    with pytest.raises(ValueError, match=f"Duplicate {error} ID"):
        build_character(asset)


def test_builder_reports_missing_trimesh(
    asset: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setitem(sys.modules, "trimesh", None)
    with pytest.raises(ValueError, match=r"requires Trimesh.*kae\[geometry\]"):
        build_character(asset)


def test_builder_requires_manifold_only_for_union(
    asset: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    pytest.importorskip("trimesh")
    monkeypatch.setitem(sys.modules, "manifold3d", None)
    assert build_character(asset).startswith(b"glTF")
    with pytest.raises(ValueError, match=r"requires Manifold.*kae\[geometry\]"):
        build_character(asset, union=True)

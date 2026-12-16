import json
from pathlib import Path
import pytest
from kae.scene import Scene


@pytest.fixture
def scene():
    return json.loads((Path(__file__).parents[1] / "examples/scene.json").read_text())


def test_scene(scene):
    data = Scene.model_validate(scene)
    meshes = list(data.meshes({}))
    assert [m["object_id"] for m in meshes] == ["base", "drum", "ball"]
    assert max(v[2] for v in meshes[0]["vertices"]) == 0
    assert meshes[1]["material"]["metallic"] == 0.3
    assert min(v[2] for v in meshes[2]["vertices"]) == pytest.approx(0.5)


@pytest.mark.parametrize("key", ["objects", "materials"])
def test_duplicates(scene, key):
    scene[key].append(scene[key][0])
    with pytest.raises(ValueError, match="Duplicate"):
        Scene.model_validate(scene)


@pytest.mark.parametrize(
    "patch",
    [{"color": [1, 0, 2]}, {"color": [1, 0]}, {"metallic": -1}, {"roughness": 1.2}],
)
def test_material(scene, patch):
    scene["materials"][0].update(patch)
    with pytest.raises(ValueError):
        Scene.model_validate(scene)


def test_unresolved_material(scene):
    scene["objects"][0]["material_id"] = "missing"
    with pytest.raises(ValueError, match="missing"):
        Scene.model_validate(scene)

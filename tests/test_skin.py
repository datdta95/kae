import json
from pathlib import Path
from struct import unpack_from

import pytest

from kae.character.builder import build_character
from kae.character.skin import skin_glb


def decode(data):
    magic, version, total, size = unpack_from("<4sIII", data)
    assert (magic, version, total) == (b"glTF", 2, len(data))
    return json.loads(data[20 : 20 + size]), data[28 + size :]


def read(tree, binary, index, fmt):
    accessor = tree["accessors"][index]
    view = tree["bufferViews"][accessor["bufferView"]]
    return unpack_from(fmt, binary, view.get("byteOffset", 0))


@pytest.fixture
def glb():
    pytest.importorskip("trimesh")
    return build_character(
        dict(
            parts=[
                dict(
                    id="body",
                    material_id="blue",
                    kind="solid",
                    primitive="box",
                    transform=dict(position=[1, 2, 3]),
                ),
                dict(id="eye", material_id="blue", kind="solid", primitive="sphere"),
            ],
            materials=[dict(id="blue", color=[0.2, 0.4, 0.8])],
        )
    )


def test_pivot_translation_and_weights(glb):
    file = skin_glb(glb, {"move": {"body": [(0, 0, 0, 0), (1, 2, 3, 4)]}})
    tree, binary = decode(file)
    skin = tree["skins"][0]
    body = next(i for i, node in enumerate(tree["nodes"]) if node["name"] == "body")
    joint = skin["joints"].index(body)
    assert tree["nodes"][body]["translation"] == [1, 3, -2]
    inverse = read(tree, binary, skin["inverseBindMatrices"], "<48f")
    assert inverse[joint * 16 + 12 : joint * 16 + 15] == (-1, -3, 2)
    node = next(node for node in tree["nodes"] if node["name"] == "mesh/body")
    attrs = tree["meshes"][node["mesh"]]["primitives"][0]["attributes"]
    assert read(tree, binary, attrs["JOINTS_0"], "<4H") == (joint, 0, 0, 0)
    assert read(tree, binary, attrs["WEIGHTS_0"], "<4f") == (1, 0, 0, 0)
    output = tree["animations"][0]["samplers"][0]["output"]
    assert read(tree, binary, output, "<6f") == (1, 3, -2, 3, 7, -5)


def test_eye_trs(glb):
    file = skin_glb(
        glb, {"blink": {"eye": [(0, 0, 0, 0), (1, 0, 0, 0, 0, 90, 0, 1, 2, 0.1)]}}
    )
    tree, binary = decode(file)
    anim = tree["animations"][0]
    outputs = {
        c["target"]["path"]: anim["samplers"][c["sampler"]]["output"]
        for c in anim["channels"]
    }
    assert read(tree, binary, outputs["rotation"], "<8f")[4:] == pytest.approx(
        (0, 0, -0.70710678, 0.70710678)
    )
    assert read(tree, binary, outputs["scale"], "<6f")[3:] == pytest.approx((1, 0.1, 2))


@pytest.mark.parametrize(
    "tracks",
    [
        {"look": {"absent": [(0, 0, 0, 0)]}},
        {"look": {"body": [(1, 0, 0, 0), (1 + 1e-10, 0, 0, 0)]}},
        {"look": {"body": [(0, 0, 0, 0, 0, 0, 0, 0, 1, 1)]}},
        {"look": {"body": [(0, 0, 0, float("nan"))]}},
        {"look": {}},
    ],
)
def test_reject_bad_track(glb, tracks):
    with pytest.raises(ValueError):
        skin_glb(glb, tracks)


def test_all_animal_parts_bind():
    pytest.importorskip("trimesh")
    path = Path(__file__).parents[1] / "examples/animals-nine.json"
    kit = json.loads(path.read_text())
    assert len(kit["assets"]) == 9
    for asset in kit["assets"].values():
        glb = build_character(asset | {"materials": kit["materials"]})
        tree, _ = decode(skin_glb(glb, {}))
        assert len(tree["skins"][0]["joints"]) == len(asset["parts"]) + 1


def test_tilted_rest_local_scale_and_combined_angles(glb):
    np = pytest.importorskip("numpy")
    from kae.scene.geometry import Transform
    from trimesh.transformations import quaternion_matrix

    rest = Transform(position=[1, 2, 3], rotation_deg=[13, -26, -48])
    track = [(0, 0, 0, 0, 0, 0, 0, 1, 1, 1), (1, 0, 0, 0, 0, -10, 0, 1, 1, 0.4)]
    tree, binary = decode(skin_glb(glb, {"tilt": {"body": track}}, rest={"body": rest}))
    skin = tree["skins"][0]
    node = next(i for i, n in enumerate(tree["nodes"]) if n["name"] == "body")
    inv = (
        np.array(read(tree, binary, skin["inverseBindMatrices"], "<48f"))
        .reshape(-1, 4, 4)[skin["joints"].index(node)]
        .T
    )
    anim = tree["animations"][0]

    def sample(path, fmt):
        idx = next(
            c["sampler"] for c in anim["channels"] if c["target"]["path"] == path
        )
        return np.array(
            read(tree, binary, anim["samplers"][idx]["output"], fmt)
        ).reshape(2, -1)

    def vertex(transform):
        x, y, z = transform.apply((0.2, 0.3, 0.4))
        return np.array([x, z, -y, 1.0])

    for i, quat in enumerate(sample("rotation", "<8f")):
        world = quaternion_matrix(np.roll(quat, 1))
        world[:3, 3] = sample("translation", "<6f")[i]
        scale = np.diag([*sample("scale", "<6f")[i], 1.0])
        target = (
            rest
            if not i
            else Transform(
                position=[1, 2, 3], rotation_deg=[13, -36, -48], scale=[1, 1, 0.4]
            )
        )
        assert world @ scale @ inv @ vertex(rest) == pytest.approx(
            vertex(target), abs=1e-6
        )


def test_soft_weights_are_normalized_and_preserve_bind_pose(glb):
    np = pytest.importorskip("numpy")
    from trimesh.transformations import quaternion_matrix

    from kae.scene.geometry import Transform

    rest = {
        "body": Transform(position=[1, 2, 3], rotation_deg=[5, 50, 3]),
        "eye": Transform(position=[1.3, 2, 3], rotation_deg=[-20, 0, 90]),
    }
    tree, binary = decode(skin_glb(glb, {}, rest=rest, soft={"body": "eye"}))
    skin = tree["skins"][0]
    part_nodes = {
        name: next(i for i, node in enumerate(tree["nodes"]) if node["name"] == name)
        for name in rest
    }
    joints = {name: skin["joints"].index(i) for name, i in part_nodes.items()}

    def attributes(name):
        node = next(node for node in tree["nodes"] if node["name"] == "mesh/" + name)
        return tree["meshes"][node["mesh"]]["primitives"][0]["attributes"]

    attrs = attributes("body")
    count = tree["accessors"][attrs["POSITION"]]["count"]
    vertices = np.array(
        read(tree, binary, attrs["POSITION"], f"<{count * 3}f")
    ).reshape(-1, 3)
    weights = np.array(
        read(tree, binary, attrs["WEIGHTS_0"], f"<{count * 4}f")
    ).reshape(-1, 4)
    indexes = read(tree, binary, attrs["JOINTS_0"], f"<{count * 4}H")
    assert indexes == (joints["body"], joints["eye"], 0, 0) * count
    assert weights.sum(axis=1) == pytest.approx(np.ones(count))
    assert weights[:, 1] == pytest.approx(np.clip((vertices[:, 0] - 1) / 0.3, 0, 1))

    inverse = np.array(read(tree, binary, skin["inverseBindMatrices"], "<48f")).reshape(
        -1, 4, 4
    )
    points = np.column_stack([vertices, np.ones(count)])
    output = np.zeros_like(points)
    for col, (name, i) in enumerate(part_nodes.items()):
        node = tree["nodes"][i]
        world = quaternion_matrix(np.roll(node["rotation"], 1))
        world[:3, 3] = node["translation"]
        output += weights[:, col, None] * (world @ inverse[joints[name]].T @ points.T).T
    assert output == pytest.approx(points, abs=1e-6)
    assert read(tree, binary, attributes("eye")["WEIGHTS_0"], "<4f") == (1, 0, 0, 0)


def test_soft_weight_interpolates_inside_segment(glb):
    from kae.scene.geometry import Transform

    rest = {
        "body": Transform(position=[0, 2, 3]),
        "eye": Transform(position=[1, 2, 3]),
    }
    tree, binary = decode(skin_glb(glb, {}, rest=rest, soft={"body": "eye"}))
    node = next(node for node in tree["nodes"] if node["name"] == "mesh/body")
    attrs = tree["meshes"][node["mesh"]]["primitives"][0]["attributes"]
    count = tree["accessors"][attrs["WEIGHTS_0"]]["count"]
    weights = read(tree, binary, attrs["WEIGHTS_0"], f"<{count * 4}f")
    assert set(weights[1::4]) == {0.5, 1.0}


@pytest.mark.parametrize(
    "mapping", [{"missing": "eye"}, {"body": "missing"}, {"body": "body"}]
)
def test_invalid_soft_pair(glb, mapping):
    with pytest.raises(ValueError, match="Invalid soft skin pair"):
        skin_glb(glb, {}, soft=mapping)


def test_coincident_soft_pivots(glb):
    from kae.scene.geometry import Transform

    with pytest.raises(ValueError, match="distinct joint centers"):
        skin_glb(
            glb,
            {},
            rest={"body": Transform(), "eye": Transform()},
            soft={"body": "eye"},
        )

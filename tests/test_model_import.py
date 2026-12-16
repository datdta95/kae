from pathlib import Path
import json
from hashlib import sha256
from shutil import copyfile, which
import subprocess

import pytest
from pydantic import ValidationError

from kae.cli import execute, parse
from kae.core.validation import Invalid
from kae.library.importer import convert
from kae.library.store import Library
from kae.scene.model import ImportRequest, Geometry, Mesh

EXAMPLES = Path(__file__).parents[1] / "examples"
TRIANGLE = dict(
    name="triangle",
    vertices=[[0, 0, 0], [1, 0, 0], [0, 1, 0]],
    faces=[[0, 1, 2]],
    colors=[[1, 0, 0.5]],
    materials=[0],
    smooth=[True],
)
GEO = dict(meshes=[TRIANGLE], bones=[], actions=[], warnings=[])


def read(name):
    return json.loads((EXAMPLES / (name + ".json")).read_text())


@pytest.mark.parametrize(
    "invalid",
    [
        {"faces": [[0, 1, 3]]},
        {"faces": [[1, 0, 1]]},
        {"smooth": []},
        {"materials": [-1]},
        {"colors": [[0, 1, 2]]},
        {"materials": [1]},
    ],
)
def test_invalid_geometry(invalid):
    with pytest.raises(ValidationError):
        Mesh.model_validate(TRIANGLE | invalid)


def test_duplicate_mesh():
    with pytest.raises(ValidationError, match="Duplicate"):
        Geometry.model_validate(GEO | dict(meshes=[TRIANGLE, TRIANGLE]))


def test_local_file_checks(tmp_path):
    req = read("cow")
    (tmp_path / "short.glb").write_bytes(b"glTF\x02\x00\x00\x00")
    (tmp_path / "bad.glb").write_bytes(b"invalid")
    (tmp_path / "link.glb").symlink_to(tmp_path / "short.glb")
    for path in (
        "short.glb",
        "bad.glb",
        "link.glb",
        "../cow.glb",
        "/tmp/file.glb",
        "a.obj",
    ):
        with pytest.raises(Invalid):
            convert(tmp_path, ImportRequest(**(req | {"file": path})))
    for field in ["author", "source", "license", "license_url"]:
        with pytest.raises(ValidationError):
            ImportRequest(**(req | {field: " "}))


def test_snapshot_and_mesh(tmp_path, monkeypatch):
    def cli(*args, data=None):
        monkeypatch.setattr("kae.cli.read_object", lambda: data)
        return execute(parse(list(args)), tmp_path)

    def blender(cmd, **opts):
        assert "--offline-mode" in cmd and "--disable-autoexec" in cmd
        d = Path(cmd[-1])
        assert (d / "source.glb").read_bytes() == raw
        (d / "geometry.json").write_text(json.dumps(GEO))
        return subprocess.CompletedProcess(cmd, 0)

    monkeypatch.setattr(subprocess, "run", blender)
    raw = b"glTF\x02\x00\x00\x00"
    (tmp_path / "new.glb").write_bytes(raw)
    cli("workspace", "init")
    req = read("cow") | dict(
        file="new.glb", sha256=sha256(raw).hexdigest(), category="prop"
    )
    entry = cli("library", "import", "model", data=req)
    assert entry["source_sha256"] == req["sha256"]
    assert entry["bounds"] == [[0, 0, 0], [1, 1, 0]]
    assert cli("library", "info", "model", "--asset", "cow") == entry
    assert cli("library", "list", "model")["entries"] == [entry]
    project = cli("project", "create", "demo")
    write = (
        "project",
        "add-scene",
        "demo",
        "--id",
        project["project_id"],
        "--revision",
        "1",
    )
    obj = dict(id="a", kind="model", model_id="cow")
    scene = dict(
        schema_version=2,
        id="park",
        name="Park",
        objects=[obj, obj | dict(id="b", transform=dict(position=[2, 0, 0]))],
    )
    for patch in [
        dict(models=None),
        dict(models=[]),
        dict(objects=[obj | {"hide_meshes": ["triangle"]}]),
        dict(objects=[obj | {"hide_meshes": ["unknown"]}]),
    ]:
        with pytest.raises(Invalid):
            cli(*write, data=scene | patch)
    with pytest.raises(FileNotFoundError):
        cli(*write, data=scene | dict(objects=[obj | dict(model_id="missing")]))
    assert cli("schema", "validate", "scene", data=scene)["valid"]
    result = cli(*write, data=scene)
    assert len(result["sources"]) == 1
    (tmp_path / "library").rename(tmp_path / "detached")
    (tmp_path / "new.glb").unlink()
    assert cli("project", "validate", "demo")["valid"]
    a, b = cli("project", "mesh", "demo", "--scene", "park")["meshes"]
    assert a["vertices"][0] == (0, 0, 0) and b["vertices"][0] == (2, 0, 0)
    assert a["colors"] == TRIANGLE["colors"]


@pytest.mark.skipif(not which("blender"), reason="Blender integration")
@pytest.mark.parametrize(
    "name,expected", [("cow", "glb"), ("mage", "glb"), ("pine", "fbx")]
)
def test_real_model(tmp_path, name, expected):
    request = ImportRequest.model_validate(read(name))
    (tmp_path / "examples").mkdir()
    copyfile(EXAMPLES.parent / request.file, tmp_path / request.file)
    model = convert(tmp_path, request)
    assert model.format == expected and model.source_sha256 == request.sha256
    if name == "mage":
        assert max(len(m.colors) for m in model.geometry.meshes) > 4
    if expected == "glb":
        assert model.geometry.bones and model.geometry.actions
    Library(tmp_path, "model").add(model.model_dump())


def test_model_pointer():
    from kae.core.validation import validate
    from kae.scene import Scene

    data = dict(
        schema_version=2,
        id="scene",
        name="Scene",
        objects=[dict(kind="model", id="item", model_id=3)],
    )
    with pytest.raises(Invalid) as error:
        validate(Scene, data, "stdin")
    assert error.value.pointer == "/objects/0/model_id"


@pytest.mark.skipif(not which("blender"), reason="Blender integration")
@pytest.mark.parametrize(
    "uri",
    [
        "external.bin",
        "data:application/octet-stream,abc",
        "data:application/octet-stream;base64,****",
    ],
)
def test_external_or_invalid_buffers(tmp_path, uri):
    import struct

    body = json.dumps(
        {"asset": {"version": "2.0"}, "buffers": [{"uri": uri, "byteLength": 3}]}
    ).encode()
    body += b" " * (-len(body) % 4)
    raw = struct.pack("<4sIII4s", b"glTF", 2, len(body) + 20, len(body), b"JSON") + body
    (tmp_path / "model.glb").write_bytes(raw)
    req = ImportRequest.model_validate(
        read("cow") | {"file": "model.glb", "sha256": None}
    )
    with pytest.raises(Invalid, match="GLB"):
        convert(tmp_path, req)

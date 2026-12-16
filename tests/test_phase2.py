"""Project transactions and geometry from the standalone CLI."""

import json
from pathlib import Path
from subprocess import run
import sys

import pytest


EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def example(name):
    return json.loads((EXAMPLES / f"{name}.json").read_text(encoding="utf-8"))


@pytest.fixture
def call(tmp_path):
    def cli(*args, data=None, code=0):
        p = run(
            [sys.executable, "-m", "kae", *args, "--json"],
            cwd=tmp_path,
            input=json.dumps(data),
            text=True,
            capture_output=True,
            timeout=15,
        )
        assert p.returncode == code, (p.stderr, p.stdout[:500])
        return json.loads(p.stdout)["error" if code else "data"]

    cli("workspace", "init")
    return cli


def test_project_flow(call, tmp_path):
    project = call("project", "create", "show")

    def add(kind, rev, data, code=0):
        return call(
            "project",
            f"add-{kind}",
            "show",
            "--id",
            project["project_id"],
            "--revision",
            str(rev),
            data=data,
            code=code,
        )

    scene = example("hosted")
    actor = example("character")
    err = add("scene", 1, scene, 2)
    assert err["pointer"] == "/objects/3/character_id"
    assert not list((tmp_path / "projects/show/scenes").iterdir())
    assert add("character", 1, actor)["revision"] == 2
    assert add("character", 2, actor, 2)["pointer"] == "/id"
    assert len(list((tmp_path / "projects/show/characters").iterdir())) == 1
    assert add("scene", 1, scene, 4)["code"] == "CONFLICT"
    assert add("scene", 2, scene)["revision"] == 3
    assert call("project", "validate", "show")["valid"]
    args = ("project", "mesh", "show", "--scene", "hosted")
    result = call(*args)
    assert result == call(*args)
    assert result["revision"] == 3
    parts = [m for m in result["meshes"] if m["object_id"] == "host"]
    assert len(parts) == 12
    assert all(m["character_id"] == actor["id"] for m in parts)
    assert max(v[2] for m in parts for v in m["vertices"]) == pytest.approx(
        actor["proportions"]["height"]
    )
    assert (
        call("project", "mesh", "show", "--scene", "absent", code=2)["pointer"]
        == "/scenes"
    )


@pytest.mark.parametrize("kind", ["scene", "character"])
def test_versioned_contracts(call, kind):
    item = example(kind)
    schema = call("schema", "show", kind, "--schema-version", "2")
    assert schema["schema_version"] == 2
    assert set(schema["schema"]["required"]) <= item.keys()
    result = call("schema", "validate", kind, data=item)
    assert result["schema_version"] == 2
    if kind == "character":
        assert len(result["identity_signature"]) == 64
    assert (
        call("schema", "validate", kind, "--schema-version", "1", data=item, code=2)[
            "pointer"
        ]
        == "/schema_version"
    )
    assert call(
        "schema", "validate", kind, data={"schema_version": 1, "id": "x", "name": "X"}
    )["valid"]


def test_reject_coordinate_overflow(call):
    scene = example("scene")
    scene["objects"][0]["transform"] = {
        "position": [1.7e308, 0, 0],
        "scale": [1e308, 1, 1],
    }
    err = call("schema", "validate", "scene", data=scene, code=2)
    assert err["code"] == "VALIDATION_FAILED"
    assert err["pointer"] == "/objects/0/transform/position/0"

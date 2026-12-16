import json
import subprocess
import sys
from pathlib import Path
from shutil import copytree

import pytest


@pytest.fixture
def run(tmp_path):
    copytree(Path(__file__).parents[1] / "config", tmp_path / "config")

    def cli(*args, code=0, stdin=""):
        result = subprocess.run(
            [sys.executable, "-m", "kae", *args, "--json"],
            cwd=tmp_path,
            input=stdin,
            text=True,
            capture_output=True,
        )
        assert result.returncode == code, result
        obj = json.loads(result.stdout)
        assert obj["ok"] == (code == 0)
        assert obj["contract_version"] == "1"
        return obj.get("data", obj.get("error"))

    return cli


def test_automation(run, tmp_path, monkeypatch):
    monkeypatch.setenv("PYTHONIOENCODING", "ascii")
    assert "project update" in run("capabilities")["commands"]
    assert "title" in run("schema", "show", "project")["schema"]["properties"]
    assert run("config", "validate")["valid"]
    for name, title in [("kids", "Học đếm"), ("machine", "Chuyển động cơ học")]:
        p = run("project", "create", name)
        assert run("project", "info", name) == p
        assert run("project", "create", name, code=4)["code"] == "PROJECT_EXISTS"
        args = ("project", "update", name, "--id", p["project_id"], "--revision", "1")
        assert (
            run(*args, stdin='{"scenes":["../a.json"]}', code=2)["code"]
            == "VALIDATION_FAILED"
        )
        assert (
            run(*args, stdin=json.dumps({"title": title}, ensure_ascii=False))[
                "revision"
            ]
            == 2
        )
        assert run(*args, stdin='{"title":"old"}', code=4)["code"] == "CONFLICT"
        assert run("project", "validate", name)["title"] == title
    (tmp_path / "projects/kids/episode.json").write_text('{"name":3}')
    assert run("project", "validate", "kids", code=2)["file"] == "episode.json"


def test_errors(run):
    assert run("project", "info", "absent", code=3)["code"] == "NOT_FOUND"
    assert run("project", "create", code=2)["code"] == "USAGE_ERROR"
    assert run("render", code=5)["code"] == "UNSUPPORTED_OPERATION"


def test_repair_reference(run, tmp_path):
    run("project", "create", "demo")
    path = tmp_path / "projects/demo/episode.json"
    path.write_text(
        json.dumps(json.loads(path.read_text()) | {"scenes": ["gone.json"]})
    )
    run("project", "validate", "demo", code=2)
    info = run("project", "info", "demo")
    run(
        "project",
        "update",
        "demo",
        "--id",
        info["project_id"],
        "--revision",
        str(info["revision"]),
        stdin='{"scenes":[]}',
    )
    assert run("project", "validate", "demo")["valid"]


def test_error_locations(run):
    p = run("project", "create", "demo")
    args = ("project", "update", "demo", "--id", p["project_id"], "--revision", "1")
    syntax = run(*args, stdin="{\n?", code=2)
    assert (syntax["file"], syntax["line"], syntax["column"]) == ("stdin", 2, 1)
    bad = run(*args, stdin='{"scenes":["/outside"]}', code=2)
    assert (bad["file"], bad["pointer"]) == ("episode.json", "/scenes/0")


def test_operator_supplied_definitions(run, tmp_path):
    p = run("project", "create", "demo")
    folder = tmp_path / "projects/demo"
    patch = {
        "scenes": ["scenes/gear.json"],
        "characters": ["characters/actor.json"],
        "animations": ["assets/turn.json"],
    }
    for kind, paths in patch.items():
        (folder / paths[0]).write_text(
            json.dumps({"schema_version": 1, "id": kind, "name": "Bánh răng"})
        )
    run(
        "project",
        "update",
        "demo",
        "--id",
        p["project_id"],
        "--revision",
        "1",
        stdin=json.dumps(patch),
    )
    assert run("project", "validate", "demo")["valid"]
    clip = folder / "assets/turn.json"
    clip.write_text("{}")
    assert run("project", "validate", "demo", code=2)["file"] == "assets/turn.json"
    clip.unlink()
    error = run("project", "validate", "demo", code=2)
    assert (error["file"], error["pointer"]) == ("episode.json", "/animations/0")

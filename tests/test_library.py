import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from kae.cli import execute, parse
from kae.core.project import Conflict
from kae.core.validation import Invalid
from kae.library.store import Library

EXAMPLES = Path(__file__).parents[1] / "examples"


def example(name):
    return json.loads((EXAMPLES / f"{name}.json").read_text())


def test_publish(tmp_path):
    lib = Library(tmp_path, "action")
    action = example("greet") | {"id": "../a/b"}
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(lib.add, [action] * 8))
    assert lib.entries() == [results[0]]
    assert len({r["sha256"] for r in results}) == 1
    with pytest.raises(Conflict):
        lib.add(action | {"name": "changed"})
    assert lib.get(action["id"]).name == action["name"]
    path = next(lib.folder.glob("*.json"))
    path.write_text(json.dumps(example("cheer")))
    with pytest.raises(Invalid):
        lib.entries()
    path.unlink()
    path.symlink_to(EXAMPLES / "greet.json")
    with pytest.raises(Invalid):
        lib.get(action["id"])


def test_portable_cast(tmp_path, monkeypatch):
    def cli(*args, data=None):
        monkeypatch.setattr("kae.cli.read_object", lambda: data)
        return execute(parse(list(args)), tmp_path)

    cli("workspace", "init")
    assert cli("library", "list", "character") == {"entries": []}
    for kind, files in [
        ("character", ["wave-actor", "rio", "pip"]),
        ("action", ["greet", "cheer"]),
        ("expression", ["delight"]),
    ]:
        for file in files:
            data = example(file)
            result = cli("library", "add", kind, data=data)
            assert (
                cli("library", "info", kind, "--asset", data["id"])["sha256"]
                == result["sha256"]
            )
            assert cli("schema", "validate", kind, data=data)["valid"]
    assert [x["id"] for x in cli("library", "list", "character")["entries"]] == [
        "character_ada",
        "pip",
        "rio",
    ]
    project = cli("project", "create", "festival")

    def write(op, revision, *args, data=None):
        return cli(
            "project",
            op,
            "festival",
            "--id",
            project["project_id"],
            "--revision",
            str(revision),
            *args,
            data=data,
        )

    for i, actor in enumerate(["character_ada", "rio", "pip"], 1):
        write("use-character", i, "--asset", actor)
    write("add-scene", 4, data=example("trio"))
    plan = example("greeting")
    with pytest.raises(Conflict):
        write("perform", 4, data=plan)
    for target, error in [("floor", Invalid), ("actor_pip", FileNotFoundError)]:
        bad = example("greeting")
        bad["bindings"][-1]["object_id"] = target
        if target == "actor_pip":
            bad["bindings"][-1]["action"] = "unknown"
        with pytest.raises(error):
            write("perform", 5, data=bad)
    assert cli("project", "info", "festival")["revision"] == 5
    assert len(write("perform", 5, data=plan)["sources"]) == 3

    def poses(frame):
        return cli(
            "project", "sample", "festival", "--clip", "hello", "--frame", str(frame)
        )["poses"]

    before = poses(19)
    assert before["actor_character_ada"] != before["actor_rio"]
    assert before["actor_character_ada"] == poses(30)["actor_pip"]
    (tmp_path / "library").rename(tmp_path / "detached")
    assert poses(19) == before
    assert cli("project", "validate", "festival")["valid"]


def test_library_diagnostics(tmp_path):
    lib = Library(tmp_path, "expression")
    lib.folder.mkdir(parents=True)
    bad = lib.folder / "bad.json"
    bad.write_bytes(b"\xff")
    with pytest.raises(Invalid, match="UTF-8") as error:
        lib.entries()
    assert error.value.file == "library/expression/bad.json"
    bad.unlink()
    bad.mkdir()
    with pytest.raises(Invalid, match="regular"):
        lib.entries()


def test_list_propagates_read_errors(tmp_path, monkeypatch):
    def denied(folder):
        raise PermissionError(folder)

    monkeypatch.setattr(Path, "iterdir", denied)
    with pytest.raises(PermissionError):
        Library(tmp_path, "action").entries()

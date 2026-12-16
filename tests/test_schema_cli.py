"""Inspect and validate local data without a workspace or a backend."""

import json
import subprocess
import sys

import pytest


def cli(root, *args, data=None, code=0):
    result = subprocess.run(
        [sys.executable, "-m", "kae", *args, "--json"],
        cwd=root,
        input=json.dumps(data) if data is not None else "",
        capture_output=True,
        encoding="utf-8",
        timeout=10,
    )
    assert result.returncode == code, result
    response = json.loads(result.stdout)
    assert response["ok"] is (code == 0)
    return response["error" if code else "data"]


@pytest.mark.parametrize("kind", ["scene", "character", "animation"])
def test_definition_schema(tmp_path, kind):
    schema = cli(tmp_path, "schema", "show", kind)["schema"]
    assert set(schema["required"]) == {"schema_version", "id", "name"}
    assert schema["additionalProperties"] is False
    item = {"schema_version": 1, "id": "g", "name": "Bánh răng"}
    assert cli(tmp_path, "schema", "validate", kind, data=item)["valid"]
    err = cli(tmp_path, "schema", "validate", kind, data=item | {"id": " "}, code=2)
    assert (err["file"], err["pointer"]) == ("stdin", "/id")
    assert not list(tmp_path.iterdir())


def test_config_and_project_schema(tmp_path):
    caps = cli(tmp_path, "capabilities")["commands"]
    for kind in ("config", "project", "scene", "character", "animation"):
        for action in ("show", "validate"):
            assert f"schema {action} {kind}" in caps
    schema = cli(tmp_path, "schema", "show", "config")["schema"]
    assert set(schema["required"]) == {"seed", "log_level"}
    assert cli(
        tmp_path, "schema", "validate", "config", data={"log_level": "INFO", "seed": 0}
    )["valid"]
    err = cli(
        tmp_path, "schema", "validate", "project", data={"schema_version": 1}, code=2
    )
    assert err["code"] == "VALIDATION_FAILED"
    assert (
        cli(tmp_path, "schema", "show", "camera", code=5)["code"]
        == "UNSUPPORTED_OPERATION"
    )
    assert cli(tmp_path, "schema", "validate", code=2)["code"] == "USAGE_ERROR"
    assert not list(tmp_path.iterdir())


def test_workspace_command(tmp_path):
    assert "workspace init" in cli(tmp_path, "capabilities")["commands"]
    assert cli(tmp_path, "workspace", "init")["path"] == "config"
    assert cli(tmp_path, "config", "validate")["valid"]
    assert cli(tmp_path, "workspace", "init", code=4)["code"] == "WORKSPACE_EXISTS"
    assert cli(tmp_path, "project", "create", "demo")["revision"] == 1
    assert cli(tmp_path, "project", "validate", "demo")["valid"]


def test_non_utf8_stdin(tmp_path):
    result = subprocess.run(
        [sys.executable, "-m", "kae", "schema", "validate", "scene", "--json"],
        cwd=tmp_path,
        input=b"\xff",
        capture_output=True,
        timeout=10,
    )
    assert result.returncode == 2
    error = json.loads(result.stdout)["error"]
    assert (error["code"], error["file"]) == ("VALIDATION_FAILED", "stdin")
    assert not list(tmp_path.iterdir())


def test_direction_cli_compiles_without_workspace(tmp_path):
    from pathlib import Path

    plan = json.loads((Path(__file__).parents[1] / "examples/parcel.json").read_text())
    caps = cli(tmp_path, "capabilities")
    assert "direction compile" in caps["commands"]
    assert caps["schema_versions"]["direction"] == [1]
    schema = cli(tmp_path, "schema", "show", "direction")["schema"]
    assert "actions" in schema["properties"]
    assert cli(tmp_path, "schema", "validate", "direction", data=plan)["valid"]
    result = cli(tmp_path, "direction", "compile", data=plan)
    assert len(result["actors"]["sky"]) == 120
    assert result["props"]["gift"][0] == [-0.75, 0.66]
    assert result["props"]["gift"][-1][0] > 0
    assert result["props"]["gift"][90][1] > result["props"]["gift"][-1][1]
    assert (
        cli(tmp_path, "direction", "compile", "extra", code=2)["code"] == "USAGE_ERROR"
    )
    plan["actions"] = [a for a in plan["actions"] if a["kind"] != "receive"]
    for args in [("schema", "validate", "direction"), ("direction", "compile")]:
        assert cli(tmp_path, *args, data=plan, code=2)["code"] == "VALIDATION_FAILED"
    assert not list(tmp_path.iterdir())

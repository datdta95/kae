"""Reusable schedules, library discovery and Blender integration."""

import json
from pathlib import Path
import shutil

import pytest
from pydantic import ValidationError

from kae.animation.sequence import Sequence
from kae.animation.skeletal import unpack
from kae.cli import Usage, execute, parse
from kae.core.project import ProjectManager
from kae.core.validation import Invalid
from kae.library.motion import Binding

ROOT = Path(__file__).resolve().parents[1]


def read(name):
    return json.loads((ROOT / "examples" / (name + ".json")).read_text())


def sequence(*timings):
    return read("meet") | {
        "segments": [
            dict(action=name, count=n, blend=b)
            for name, (n, b) in zip(("Walking_A", "Idle", "Cheer"), timings)
        ]
    }


@pytest.mark.parametrize(
    "timings",
    [
        [],
        [(0, 0)],
        [(2, 1)],
        [(3, 0), (2, 2)],
        [(2, 0), (3, 2)],
        [(4, 0), (4, 3), (4, 2)],
        [(1200, 0), (1, 0)],
    ],
)
def test_invalid_overlap(timings):
    with pytest.raises(ValidationError):
        Sequence.model_validate(sequence(*timings))


def test_schedule():
    seq = Sequence.model_validate(read("meet"))
    assert seq.duration == 120
    assert [s["start"] for s in seq.schedule()] == [1, 37, 49, 82, 104]


@pytest.mark.parametrize(
    "patch",
    [
        {"sequence": None},
        {"action": "Idle"},
        {"loop": True},
        {"donor_id": "mage"},
    ],
)
def test_exclusive_binding(patch):
    with pytest.raises(ValidationError):
        Binding.model_validate(read("glade-motion")["bindings"][0] | patch)


@pytest.fixture
def cli(tmp_path, monkeypatch):
    def run(*args, data=None):
        monkeypatch.setattr("kae.cli.read_object", lambda: data)
        return execute(parse(list(args)), tmp_path)

    run("workspace", "init")
    return run


def test_library(cli):
    cli("library", "add", "sequence", data=read("meet"))
    find = ("library", "search", "sequence")
    assert cli(*find, "--query", "walk SIT")["entries"][0]["duration_frames"] == 120
    assert cli(*find, "--query", "walk jump")["count"] == 0
    for options in [
        ("--query", "___"),
        ("--category", "character"),
        ("--asset", "mage"),
        ("--license", "CC0"),
    ]:
        with pytest.raises(Usage):
            cli(*find, *options)


@pytest.mark.skipif(not shutil.which("blender"), reason="Blender integration")
def test_native_sequence(tmp_path, cli):
    (tmp_path / "examples").mkdir()
    manifest = read("mage")
    shutil.copyfile(ROOT / manifest["file"], tmp_path / manifest["file"])
    cli("library", "import", "model", data=manifest)
    search = ("library", "search")
    assert (
        cli(*search, "model", "--category", "character", "--license", "cc0-1.0")[
            "count"
        ]
        == 1
    )
    assert cli(*search, "model", "--category", "prop")["count"] == 0
    assert cli(*search, "motion", "--asset", "rogue")["count"] == 0
    actions = cli(*search, "motion", "--asset", "mage", "--query", "sit floor")[
        "entries"
    ]
    assert "Sit_Floor_Idle" in {a["action"] for a in actions}
    cli("library", "add", "sequence", data=sequence((6, 0), (6, 1)))
    missing = sequence((11, 0)) | dict(id="missing")
    missing["segments"][0]["action"] = "Unknown"
    cli("library", "add", "sequence", data=missing)
    project = cli("project", "create", "demo")
    ref = ["--id", project["project_id"], "--revision"]
    scene = read("glade")
    scene["objects"] = scene["objects"][:1]
    cli("project", "add-scene", "demo", *ref, "1", data=scene)
    plan = read("glade-motion")
    binding = plan["bindings"][0]
    plan.update(duration_frames=11, bindings=[binding], tracks=[])
    args = ("project", "animate", "demo", *ref, "2")
    track = read("glade-motion")["tracks"][0]
    track["keyframes"] = track["keyframes"][:2]
    track["keyframes"][1]["frame"] = 11
    track["keyframes"][1]["transform"]["rotation_deg"][2] += 10
    for change, pattern in [
        ({"duration_frames": 12}, "11 frames"),
        ({"bindings": [binding | dict(sequence="missing")]}, "unknown action"),
        ({"tracks": [track]}, "fixed scale"),
    ]:
        with pytest.raises(Invalid, match=pattern):
            cli(*args, data=plan | change)
    assert cli(*args, data=plan)["revision"] == 3
    (tmp_path / "library").rename(tmp_path / "offline")
    (tmp_path / "examples").rename(tmp_path / "originals")
    _, _, _, clip = ProjectManager(tmp_path).animation("demo", "arrival")
    baked = clip.skeletal[0]
    assert baked.plant and baked.ground
    for frame in baked.frames:
        assert min(min(unpack(v)[2::3]) for v in frame.values()) == pytest.approx(0)
    info = cli("project", "sample", "demo", "--clip", "arrival", "--frame", "6")[
        "skeletal"
    ]["host"]
    assert info["transition"] == dict(weight=0.5, **{"from": "Walking_A"})
    assert info["action"] == "Idle" and info["sequence"] == "meet"
    assert "transition" not in baked.summary(7)
    assert baked.summary(1)["sha256"] != baked.summary(11)["sha256"]

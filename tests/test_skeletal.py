"""Offline timing, portable geometry and real rig regression coverage."""

from array import array
from pathlib import Path
import json
import shutil

import pytest
from pydantic import ValidationError

from kae.animation import Animation
from kae.animation.skeletal import SkeletalTrack, pack, unpack
from kae.cli import execute, parse
from kae.core.validation import Invalid
from kae.library.motion import MotionPlan
from kae.render import render_frame, sample
from kae.render.movie import Movie, movie_packet
from kae.scene import Scene

ROOT = Path(__file__).resolve().parents[1]


def read(name):
    return json.loads((ROOT / "examples" / (name + ".json")).read_text())


def track():
    return dict(
        object_id="guest",
        model_sha256="0" * 64,
        geometry_sha256="1" * 64,
        action="Hop",
        start_frame=2,
        loop=False,
        mapped_bones=[],
        warnings=[],
        counts={"body": 3},
        frames=[{"body": pack(array("f", [x] * 9))} for x in (0, 1)],
    )


def test_sampled_motion():
    clip = Animation(
        schema_version=2,
        id="a",
        name="a",
        scene_id="s",
        fps=12,
        duration_frames=4,
        skeletal=[track()],
    )
    assert sample(clip, 1)["skeletal"]["guest"]["sample"] == 0
    assert (
        sample(clip, 2)["skeletal"]["guest"]["sha256"]
        != sample(clip, 3)["skeletal"]["guest"]["sha256"]
    )
    assert render_frame(clip, 1)["deformations"]["guest"] == {}
    assert (
        render_frame(clip, 3)["deformations"] == render_frame(clip, 4)["deformations"]
    )
    assert list(unpack(clip.skeletal[0].vertices(37, 24)["body"])) == [0.5] * 9
    assert clip.skeletal[0].vertices(24, 24) == {}
    with pytest.raises(ValueError, match="requires a model"):
        clip.validate_scene(Scene(schema_version=2, id="s", name="Empty", objects=[]))


@pytest.mark.parametrize(
    "alteration",
    [
        {"frames": [{}]},
        {"counts": {"body": -1}},
        {"frames": [{"body": "!" * 48}]},
        {"frames": [{"body": pack(array("f", [float("nan")] * 9))}]},
        {"frames": [{"body": "ABCD"}]},
        {"donor_sha256": "a" * 64},
    ],
)
def test_corrupt_samples(alteration):
    with pytest.raises(ValidationError):
        SkeletalTrack.model_validate(track() | alteration)


def test_motion_contract():
    data = read("festival-motion")
    MotionPlan.model_validate(data)
    for change in (
        {"fps": 61},
        {"duration_frames": 481},
        {"bindings": []},
        {"bindings": data["bindings"] * 2},
    ):
        with pytest.raises(ValidationError):
            MotionPlan.model_validate(data | change)
    for change in (
        {"donor_file": None},
        {"mapping": {"a": "x", "b": "x"}},
        {"start_frame": 73},
    ):
        with pytest.raises(ValidationError):
            MotionPlan.model_validate(
                data | {"bindings": [data["bindings"][1] | change]}
            )


@pytest.mark.skipif(not shutil.which("blender"), reason="Blender integration")
def test_real_retarget_portability(tmp_path, monkeypatch):
    def run(*args, data=None):
        monkeypatch.setattr("kae.cli.read_object", lambda: data)
        return execute(parse(list(args)), tmp_path)

    run("workspace", "init")
    (tmp_path / "examples").mkdir()
    for name in ("mage", "rogue", "cow"):
        manifest = read(name)
        shutil.copyfile(ROOT / manifest["file"], tmp_path / manifest["file"])
        run("library", "import", "model", data=manifest)
    project = run("project", "create", "demo")
    ref = ["--id", project["project_id"], "--revision"]
    scene = read("festival")
    scene["objects"] = scene["objects"][:3]
    run("project", "add-scene", "demo", *ref, "1", data=scene)
    plan = read("festival-motion") | dict(duration_frames=3, fps=12)
    args = ["project", "animate", "demo", *ref, "2"]
    bad = plan["bindings"][1]
    for patch, pattern in [
        ({"action": "unknown"}, "unknown action"),
        ({"file": "examples/cow.glb"}, "mismatch"),
        ({"mapping": {"wrong": "head"}}, "Unknown source"),
        ({"object_id": "visitor", "file": "examples/cow.glb"}, "Incompatible"),
    ]:
        with pytest.raises(Invalid, match=pattern):
            run(*args, data=plan | dict(bindings=[bad | patch]))
    assert run("project", "info", "demo")["revision"] == 2
    result = run(*args, data=plan)
    assert result["revision"] == 3
    assert result["sources"][1]["donor"]["id"] == "mage"
    assert len(result["sources"][1]["mapped_bones"]) == 41
    (tmp_path / "library").rename(tmp_path / "offline")
    (tmp_path / "examples").rename(tmp_path / "originals")
    assert run("project", "validate", "demo")["valid"]

    def pose(frame):
        return run(
            "project", "sample", "demo", "--clip", "chorus", "--frame", str(frame)
        )["skeletal"]

    first, last = pose(1), pose(3)
    assert all(
        first[obj]["sha256"] != last[obj]["sha256"]
        for obj in ("friend", "host", "visitor")
    )
    from kae.core.project import ProjectManager

    _, stage, actors, clip = ProjectManager(tmp_path).animation("demo", "chorus")
    packet = movie_packet(
        stage, actors, clip, Movie.model_validate(read("meadow-movie"))
    )
    assert len(packet["frames"]) == 6
    assert packet["frames"][2]["deformations"] == render_frame(clip, 2)["deformations"]
    assert packet["frames"][1]["deformations"] != packet["frames"][0]["deformations"]
    assert "Spellbook" not in packet["frames"][0]["deformations"]["host"]
    next(
        m for m in stage.models["mage"].geometry.meshes if m.name == "Mage_Head"
    ).vertices.reverse()
    with pytest.raises(ValueError, match="vertex order"):
        clip.validate_scene(stage)


def test_resample_budget_and_isolation(monkeypatch):
    import kae.render as render

    clip = Animation(
        schema_version=2,
        id="a",
        name="A",
        scene_id="s",
        fps=1,
        duration_frames=4,
        skeletal=[track()],
    )
    result = render_frame(clip, 2)
    result["deformations"]["guest"].clear()
    assert "body" in clip.skeletal[0].frames[0]
    monkeypatch.setattr(render, "MAX_POINTS", 9)
    render.check_render_budget(clip, range(1, 5))
    with pytest.raises(ValueError, match="output fps"):
        render.check_render_budget(clip, range(1, 97), 24)

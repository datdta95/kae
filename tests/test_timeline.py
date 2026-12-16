"""Timeline assembly, deterministic speech and animation interactions."""

from copy import deepcopy
import json
from pathlib import Path
import shutil

import pytest
from pydantic import ValidationError

from kae.cli import execute, parse
from kae.core.validation import Invalid
from kae.render.timeline import Timeline

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def example(name):
    return json.loads((EXAMPLES / f"{name}.json").read_text())


@pytest.fixture
def inspect_plan(tmp_path, monkeypatch):
    def cli(*args, data=None):
        monkeypatch.setattr("kae.cli.read_object", lambda: data)
        return execute(parse(list(args)), tmp_path)

    cli("workspace", "init")
    (tmp_path / "examples").mkdir()
    for cue in example("ball-film")["audio"]:
        shutil.copy(EXAMPLES.parent / cue["file"], tmp_path / cue["file"])
    p = cli("project", "create", "film")
    for actor, character in (("ada", "wave-actor"), ("rio", "rio")):
        for kind, name in (
            ("character", character),
            ("scene", "park-" + actor),
            ("animation", "lift-" + actor),
        ):
            p = cli(
                "project",
                "add-" + kind,
                "film",
                "--id",
                p["project_id"],
                "--revision",
                str(p["revision"]),
                data=example(name),
            )

    def inspect(plan):
        return cli("project", "inspect-timeline", "film", data=plan)

    return inspect


def test_two_shots(inspect_plan):
    data = example("ball-film")
    report = inspect_plan(data)
    assert report["frames"] == 72 and report["audio_tracks"] == 4
    assert report["shots"][1]["start_frame"] == 43
    frames = report["samples"]
    assert frames[33]["interactions"][0]["kind"] == "right_hand"
    assert [e["kind"] for e in frames[34]["interactions"]] == ["look"]
    assert frames[46]["interactions"][0]["kind"] == "left_hand"
    assert frames[4]["mouths"]["ada"][0] > 0.5
    assert frames[15]["mouths"]["ada"] == [0, 0]
    assert frames[44]["mouths"]["rio"][0] > 0.5
    data["audio"] = data["audio"][2:]
    assert inspect_plan(data)["samples"] == frames


def test_manual_shapes(inspect_plan):
    data = example("ball-film")
    data["audio"] = data["audio"][2:3]
    data["audio"][0]["speech"]["keys"] = [
        dict(frame=4, shape="round"),
        dict(frame=7, shape="closed"),
    ]
    result = inspect_plan(data)["samples"]
    assert result[5]["mouths"]["ada"] == [0.72, 1]
    assert result[6]["mouths"]["ada"] == [0, 0]


def test_trim_and_repeat(inspect_plan):
    data = example("ball-film")
    shot = data["shots"][1] | dict(first=3, count=6, interactions=[])
    data.update(shots=[shot, shot], audio=[])
    report = inspect_plan(data)
    assert report["frames"] == 12
    assert report["shots"][1]["start_frame"] == 7
    assert not report["audio_tracks"]


@pytest.mark.parametrize(
    "change", ["actor", "target", "conflict", "range", "clip", "speech"]
)
def test_invalid_binding(inspect_plan, change):
    data = example("ball-film")
    s = data["shots"][0]
    if change in ("actor", "target"):
        s["interactions"][0][change] = "missing"
    elif change == "conflict":
        s["interactions"].append(deepcopy(s["interactions"][0]))
    elif change == "range":
        s["first"] = 2
    elif change == "clip":
        s["clip"] = "missing"
    else:
        data["audio"][2]["speech"]["actor"] = "rio"
    with pytest.raises(Invalid):
        inspect_plan(data)


@pytest.mark.parametrize(
    "change", ["long", "overlap", "late", "key", "loop", "speech_range"]
)
def test_invalid_timing(change):
    data = example("ball-film")
    cue = data["audio"][2]
    if change == "long":
        data["shots"][0]["count"] = 480
    elif change == "overlap":
        data["audio"].append(cue)
    elif change == "late":
        data["audio"][0]["start_frame"] = 73
    elif change == "key":
        cue["speech"]["keys"] = [dict(frame=1, shape="closed")]
    elif change == "loop":
        cue["loop"] = True
    else:
        cue["speech"]["end_frame"] = 73
    with pytest.raises(ValidationError):
        Timeline.model_validate(data)

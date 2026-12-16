"""Production tests require neither Blender nor a GPU."""

import json
from pathlib import Path
import wave
import subprocess
import sys

import pytest
from pydantic import ValidationError

from kae.story import Story
from kae.story.compile import compile_take
from kae.story.stage import render_film, stage
from kae.delivery import Film
from kae.core.project import Conflict


@pytest.fixture
def spec():
    return json.loads((Path(__file__).parents[1] / "examples/kinetic.json").read_text())


def test_split_preserves_action_and_audio(tmp_path, spec):
    spec["soundtrack"] = "master.wav"
    s = spec["shots"][0]
    s["frames"] = 481
    s["objects"]["gauge"]["plays"][0]["end"] = 481
    rate = 22050
    pcm = b"\x03\x01" * (481 * rate // 24)
    with wave.open(str(tmp_path / "master.wav"), "wb") as w:
        w.setparams((1, 2, rate, 0, "NONE", ""))
        w.writeframes(pcm)
    data = Story.model_validate(spec)
    report = stage(tmp_path, data)
    assert [seg["frames"] for seg in report["segments"]] == [480, 1]
    dest = tmp_path / report["workspace"]
    raw = b""
    for path in sorted(dest.glob("part*.wav")):
        with wave.open(str(path)) as w:
            raw += w.readframes(w.getnframes())
    assert raw == pcm
    assert json.loads((dest / "film.json").read_text())["jobs"] == [1, 2]
    scene, _, _ = compile_take(data, data.shots[0], 481, 1)
    assert scene.objects[1].transform.rotation_deg[1] == 55
    with pytest.raises(Conflict):
        stage(tmp_path, data)


def test_phoneme_shapes_and_crop(spec):
    spec["assets"]["pointer"]["mouth"] = "dial"
    s = spec["shots"][0]
    s["dialogue"] = [
        dict(
            actor="gauge",
            speaker="A",
            text="Boat",
            start=2,
            end=8,
            phonemes=[dict(ms=0, phone="b"), dict(ms=50, phone="o")],
        )
    ]
    data = Story.model_validate(spec)
    scene, clip, _ = compile_take(data, data.shots[0], 2, 9)
    assert scene.objects[0].transform.scale == [2, 2, 0.24]
    keys = clip.tracks[0].keyframes
    assert keys[1].transform.scale[0] < 2 and keys[1].transform.scale[2] > 0.24
    assert keys[-1].transform.scale == [2, 2, 0.24]
    s["dialogue"] *= 2
    with pytest.raises(ValidationError):
        Story.model_validate(spec)


@pytest.mark.parametrize(
    "bad", ["asset", "group", "loop", "camera", "duration", "material"]
)
def test_invalid_reference(spec, bad):
    s = spec["shots"][0]
    if bad == "asset":
        s["objects"]["gauge"]["asset"] = "missing"
    if bad == "group":
        spec["actions"]["sweep"]["group"] = "other"
    if bad == "loop":
        s["objects"]["gauge"]["plays"][0]["repeat"] = 2
    if bad == "camera":
        s["movie"]["camera_keys"] = [dict(s["movie"]["camera"], frame=25)]
    if bad == "duration":
        s["frames"] = 3
    if bad == "material":
        spec["materials"].pop()
    with pytest.raises(ValidationError):
        Story.model_validate(spec)


def test_bad_master_does_not_publish(tmp_path, spec):
    spec["soundtrack"] = "bad.wav"
    (tmp_path / "bad.wav").write_bytes(b"!bad")
    with pytest.raises(ValueError):
        stage(tmp_path, Story.model_validate(spec))
    assert not list((tmp_path / "outputs/stories").iterdir())


def test_library_and_cli(tmp_path, spec):
    def cli(*args, data, code=0):
        p = subprocess.run(
            [sys.executable, "-m", "kae", *args, "--json"],
            cwd=tmp_path,
            input=json.dumps(data),
            text=True,
            capture_output=True,
        )
        assert p.returncode == code, p.stdout + p.stderr
        return json.loads(p.stdout)

    kit = {k: spec.pop(k) for k in ("materials", "assets", "actions")}
    kit.update(id="indicators", name="Instruments", schema_version=1)
    assert cli("library", "add", "kit", data=kit)["ok"]
    staged = cli(
        "story",
        "stage",
        "--asset",
        "indicators",
        "--clip",
        "reading",
        "--frame",
        "21",
        "--limit",
        "4",
        data=spec,
    )
    assert staged["data"]["frames"] == 4
    assert (
        cli("story", "stage", "--limit", "5", data=spec, code=2)["error"]["code"]
        == "USAGE_ERROR"
    )
    assert (
        cli("story", "stage", "--asset", "missing", data=spec, code=3)["error"]["code"]
        == "NOT_FOUND"
    )


def test_order_resume_and_prune(tmp_path, monkeypatch):
    history = []

    def dispatch(root, command, action, key, limit, episode):
        history.append((action, key))
        if action == "build":
            return {"jobs": episode.jobs}
        return {"status": "complete"}

    monkeypatch.setattr("kae.story.stage.dispatch", dispatch)
    film = Film(schema_version=1, id="film", jobs=[3, 2, 3])
    assert render_film(tmp_path, film, True)["jobs"] == film.jobs
    assert history == [
        ("info", "3"),
        ("info", "2"),
        ("run", "3"),
        ("prune", "3"),
        ("run", "2"),
        ("prune", "2"),
        ("build", None),
    ]


def test_unison_subtitles_clipped_to_preview(spec):
    from kae.story.subtitles import subtitles

    spec["shots"][0]["dialogue"] = [
        dict(speaker=name, text="Yes!", start=3, end=16) for name in ["A", "B"]
    ]
    item = Story.model_validate(spec)
    assert subtitles(item, 5, 6) == ["1\n00:00:00,000 --> 00:00:00,250\nA & B: Yes!\n"]
    assert subtitles(item, 16, 8) == []


def test_paused_job_does_not_publish_or_prune(tmp_path, monkeypatch):
    def dispatch(root, command, action, key, limit, episode):
        assert action in ("info", "run")
        return {"status": "paused"}

    monkeypatch.setattr("kae.story.stage.dispatch", dispatch)
    assert (
        render_film(tmp_path, Film(schema_version=1, id="demo", jobs=[1]), True)[
            "status"
        ]
        == "paused"
    )

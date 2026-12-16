import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from kae.character.presets import Performance, PRESETS, supported
from kae.cli import execute, parse, Usage
from kae.core.project import Conflict
from kae.story import Kit, Story
from kae.story.compile import compile_take

EXAMPLES = Path(__file__).parents[1] / "examples"


@pytest.fixture
def spec():
    kit = json.loads((EXAMPLES / "animals-nine.json").read_text())
    kit.pop("name")
    return kit | json.loads((EXAMPLES / "animals-acting.json").read_text())


def test_catalog_and_clips(spec):
    story = Story.model_validate(spec)
    seen = set()
    for asset in story.assets.values():
        clips = Performance(asset).tracks()
        assert set(clips) == set(supported(asset))
        seen.update(clips)
        for name, parts in clips.items():
            for keys in parts.values():
                assert len(keys) == PRESETS[name].frames
                assert keys[0][1:] == keys[-1][1:] == (0, 0, 0, 0, 0, 0, 1, 1, 1)
                assert any(k[1:] != keys[0][1:] for k in keys)
    assert seen == set(PRESETS)


def test_unsupported_and_authored_priority(spec):
    spec["shots"] = spec["shots"][:1]
    shot = spec["shots"][0]
    shot["objects"] = {
        "cat": dict(asset="cat", plays=[dict(action="kae-flap", end=25)])
    }
    with pytest.raises(ValidationError, match="jump/cat"):
        Story.model_validate(spec)
    spec["actions"]["kae-flap"] = dict(
        keys=[dict(at=0), dict(at=1, position=[1, 0, 0])]
    )
    story = Story.model_validate(spec)
    _, clip, _ = compile_take(story, story.shots[0], 1, 25)
    keys = clip.tracks[0].keyframes
    assert keys[-1].transform.position[0] == pytest.approx(
        keys[0].transform.position[0] + 1
    )


def test_repeat_and_cropped_window(spec):
    shot = spec["shots"][0]
    shot["objects"] = {
        "cat": dict(
            asset="cat", plays=[dict(action="kae-hop", start=10, end=58, repeat=2)]
        )
    }
    story = Story.model_validate(spec)
    _, clip, _ = compile_take(story, story.shots[0], 1, 96)
    _, crop, _ = compile_take(story, story.shots[0], 22, 25)
    keys = {k.frame: k.transform for k in clip.tracks[0].keyframes}
    assert keys[1] == keys[10] == keys[34] == keys[58] == keys[96]
    assert keys[22] == keys[46] and keys[22].position[2] > keys[1].position[2]
    assert [k.transform for k in crop.tracks[0].keyframes] == [
        keys[f] for f in range(22, 47)
    ]


def test_mouth_stacks_with_expression(spec):
    shot = spec["shots"][0]
    shot["objects"] = {
        "cat": dict(asset="cat", plays=[dict(action="kae-surprised", end=25)])
    }
    shot["dialogue"] = [
        dict(
            actor="cat",
            speaker="A",
            text="Oh",
            start=12,
            end=14,
            phonemes=[dict(ms=0, phone="o")],
        )
    ]
    story = Story.model_validate(spec)
    _, clip, _ = compile_take(story, story.shots[0], 1, 25)
    keys = next(
        t.keyframes
        for t in clip.tracks
        if t.object_id == "cat." + story.assets["cat"].mouth
    )
    assert (
        keys[12].transform.scale[2]
        > keys[9].transform.scale[2]
        > keys[0].transform.scale[2]
    )


def test_cli(tmp_path, monkeypatch):
    kit = Kit.model_validate_json((EXAMPLES / "animals-nine.json").read_text())
    monkeypatch.setattr("kae.cli.Library.get", lambda self, name: kit)

    def run(*args):
        return execute(parse(["character", *args]), tmp_path)

    assert len(run("presets")["presets"]) == 12
    assert "kae-flap" not in run("presets", "cat", "--asset", kit.id)["presets"]
    with pytest.raises(Usage):
        run("skin", "cat", "--asset", kit.id, "--union")
    with pytest.raises(Usage):
        run("presets", "cat")
    pytest.importorskip("trimesh")
    result = run("skin", "duck", "--asset", kit.id)
    assert result["rigged"] and "kae-flap" in result["clips"]
    assert result["bones"] == 1 + len(kit.assets["duck"].parts)
    assert (tmp_path / result["path"]).read_bytes()[:4] == b"glTF"
    with pytest.raises(Conflict):
        run("skin", "duck", "--asset", kit.id)


def test_single_limb_catalog_matches_export(spec):
    asset = Story.model_validate(spec).assets["cat"]
    asset.parts = [next(p for p in asset.parts if "legL" in p.groups)]
    asset.mouth = None
    assert supported(asset) == list(Performance(asset).tracks()) == ["kae-hop"]


def test_blink_keeps_body_interpolation(spec):
    spec["actions"]["grow"] = dict(
        group="body", keys=[dict(at=0), dict(at=1, scale=[2, 2, 2])]
    )
    plays = [dict(action="grow", end=25)] * 2
    spec["shots"][0]["objects"] = {"cat": dict(asset="cat", plays=plays)}

    def body():
        story = Story.model_validate(spec)
        _, clip, _ = compile_take(story, story.shots[0], 1, 25)
        part = next(p for p in story.assets["cat"].parts if p.groups == ["body"])
        return next(t for t in clip.tracks if t.object_id == "cat." + part.id)

    original = body()
    plays.append(dict(action="kae-blink", start=10, end=16))
    assert body() == original

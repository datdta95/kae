"""The default suite exercises the complete preview workflow without EGL."""

from pathlib import Path
import json
import wave

import pytest

from kae.backends.blender import RenderError
from kae.cli import Usage, execute, parse
from kae.core.project import Conflict
from kae.story import Story, Kit
from kae.story.compile import compile_take
from kae.story import preview as gl
from kae.character import export

EXAMPLES = Path(__file__).parents[1] / "examples"


@pytest.fixture
def story():
    return Story.model_validate_json((EXAMPLES / "kinetic.json").read_text())


def test_placement_matches_blender_track(story):
    shot = story.shots[0]
    shot.objects["gauge"].size = 0.6
    shot.objects["gauge"].position = [0.2, 0.3, -0.1]
    scene, animation, _ = compile_take(story, shot, 1, 24)
    for i in (1, 7, 24):
        pose = animation.sample(i)["gauge.bar"]
        assert gl.batches(scene, animation, i)["box"][0][:9] == pytest.approx(
            pose.position + pose.rotation_deg + pose.scale
        )


@pytest.mark.parametrize(
    "args",
    [
        "story preview",
        "story assemble --clip x",
        "story preview --clip x --limit 481",
        "story stage --width 640",
        "character build cat",
        "character rig cat --union",
        "character build --asset zoo",
        "character rig",
        "capabilities --union",
    ],
)
def test_flags(args, tmp_path):
    with pytest.raises(Usage):
        execute(parse(args.split()), tmp_path)


def fake(work, *args):
    (work / "movie.mp4").write_bytes(b"preview")
    return "fake"


def test_clip_audio_and_conflict(tmp_path, story, monkeypatch):
    monkeypatch.setattr(gl, "_encode", fake)
    story.shots.append(story.shots[0].model_copy(update={"id": "second"}))
    story.soundtrack = "voice.wav"
    with wave.open(str(tmp_path / "voice.wav"), "wb") as w:
        w.setparams((1, 2, 24000, 0, "NONE", ""))
        w.writeframes(b"".join(i.to_bytes(2, "little") * 1000 for i in range(48)))
    result = gl.preview(tmp_path, story, "second", 23, 480, 640)
    assert result["frames"] == 2
    out = tmp_path / result["path"]
    with wave.open(str(out.with_name("sound.wav"))) as audio:
        assert audio.getnframes() == 2000
        assert int.from_bytes(audio.readframes(1), "little") == 46
    with pytest.raises(Conflict):
        gl.preview(tmp_path, story, "second", 23, 480, 640)
    with pytest.raises(ValueError):
        gl.preview(tmp_path, story, "missing", 1, 20, 640)
    with pytest.raises(ValueError):
        gl.preview(tmp_path, story, "second", 25, 20, 640)


def test_failed_render_cleanup(tmp_path, story, monkeypatch):
    def fail(*args):
        raise RenderError("missing EGL")

    monkeypatch.setattr(gl, "_encode", fail)
    with pytest.raises(RenderError):
        gl.preview(tmp_path, story, "reading", 1, 24, 1920)
    assert not list((tmp_path / "outputs/previews").iterdir())


def test_receipt_and_assembly(tmp_path, story, monkeypatch):
    monkeypatch.setattr(gl, "_encode", fake)
    with pytest.raises(RenderError):
        gl.assemble(tmp_path, story)
    path = tmp_path / gl.preview(tmp_path, story, "reading", 1, 24, 1920)["path"]
    path.write_bytes(b"changed")
    with pytest.raises(RenderError):
        gl.assemble(tmp_path, story)
    path.write_bytes(b"preview")
    story.shots[0].movie.camera.lens_mm = 75
    with pytest.raises(RenderError):
        gl.assemble(tmp_path, story)
    story.shots[0].movie.camera.lens_mm = 50

    def join(inputs, out):
        assert inputs == [path]
        out.write_bytes(b"ok")
        return dict(frames=24)

    monkeypatch.setattr(gl, "concatenate", join)
    assert (tmp_path / gl.assemble(tmp_path, story)["path"]).read_bytes() == b"ok"
    with pytest.raises(Conflict):
        gl.assemble(tmp_path, story)


def test_kit_export(tmp_path, monkeypatch):
    kit = Kit.model_validate(json.loads((EXAMPLES / "animals-nine.json").read_text()))
    assert len(kit.assets) == 9
    monkeypatch.setattr(export, "build_character", lambda payload, union: b"glTF")
    result = export.export_character(tmp_path, kit, "cat", False)
    assert (tmp_path / result["path"]).read_bytes() == b"glTF"
    with pytest.raises(Conflict):
        export.export_character(tmp_path, kit, "cat", False)
    with pytest.raises(ValueError):
        export.export_character(tmp_path, kit, "../cat", False)


def test_overlapping_scale_uses_baked_track(story):
    shot = story.shots[0]
    shot.frames = 3
    play = shot.objects["gauge"].plays[0]
    play.end = 3
    shot.objects["gauge"].plays.append(play.model_copy())
    story.actions[play.action].keys[-1].scale = [2, 2, 2]
    scene, anim, _ = compile_take(story, shot, 1, 3)
    assert gl.batches(scene, anim, 2)["box"][0][6] == pytest.approx(0.13 * 2.5)


def test_atomic_publish_race(tmp_path):
    src = tmp_path / "work"
    src.mkdir()
    (src / "movie.mp4").write_bytes(b"render")
    dst = tmp_path / "occupied"
    dst.mkdir()
    with pytest.raises(Conflict):
        gl._publish(src, dst)
    assert not list(dst.iterdir())


def test_shifted_repeated_keys(story):
    from kae.story.compile import _key_frames
    from math import ceil, floor

    shot = story.shots[0]
    play = shot.objects["gauge"].plays[0]
    play.start = 14
    play.end = 43200
    play.repeat = 480
    act = story.actions[play.action]
    for start, last in [(1, 4), (44, 57), (9000, 9479), (43199, 43200)]:
        expected = {start, last}
        for i in range(play.repeat):
            for key in act.keys:
                f = play.start + (i + key.at) * (play.end - play.start) / play.repeat
                expected.update(a for a in (ceil(f), floor(f)) if start <= a <= last)
        assert _key_frames(act, play, start, last) == expected


def test_receipt_bound_to_shot(tmp_path, story, monkeypatch):
    monkeypatch.setattr(gl, "_encode", fake)
    story.shots.append(story.shots[0].model_copy(update={"id": "other"}))
    path = tmp_path / gl.preview(tmp_path, story, "reading", 1, 24, 1920)["path"]
    import shutil

    shutil.copytree(path.parent, path.parent.with_name("kinetic-other-1-24-1920"))
    with pytest.raises(RenderError, match="Preview changed"):
        gl.assemble(tmp_path, story)


def test_animals_script_with_reusable_kit(tmp_path, monkeypatch):
    import kae.cli as cli

    def data(file):
        return json.loads((EXAMPLES / file).read_text())

    monkeypatch.setattr(cli, "read_object", lambda: data("animals-nine.json"))
    execute(parse(["workspace", "init"]), tmp_path)
    execute(parse(["library", "add", "kit"]), tmp_path)
    monkeypatch.setattr(cli, "read_object", lambda: data("animals-preview.json"))
    monkeypatch.setattr(gl, "_encode", fake)
    result = execute(
        parse("story preview --clip hello --asset animals-nine".split()), tmp_path
    )
    assert result["frames"] == 120 and result["width"] == 1280
    assert result["audio"] is False

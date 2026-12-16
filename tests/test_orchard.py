from pathlib import Path
import json
import pytest
from examples.picnic import write
from kae.backends.opengl import renderer
from kae.backends.blender import RenderError
from kae.character.creator import Cast, create
from kae.story import Line, Kit
from kae.story.compile import compile_take, mouth
from kae.story.plan import Plan, direct
from kae.story.score import Score, mix


def test_orchard_cues_and_time_windows(tmp_path: Path, monkeypatch):
    write(tmp_path, True)
    kit = create(
        Kit.model_validate_json((tmp_path / "orchard.json").read_text()),
        Cast.model_validate_json((tmp_path / "grove.json").read_text()),
    )
    assert "ribbon" in {p.id for p in kit.assets["pipkin"].parts}
    assert "pocket" in {p.id for p in kit.assets["maple"].parts}
    spec = json.loads((tmp_path / "picnic-en-2.json").read_text())
    spec["actions"] = spec["actions"][1:3]
    calls = []

    def voice(path, lang, text, speed, pitch, spread):
        calls.append(lang)
        return 8000, bytes(16000), [dict(ms=0, phone="a")]

    monkeypatch.setattr("kae.story.plan.record", voice)
    plan = Plan.model_validate(spec)
    story, _ = direct(plan, kit, tmp_path)
    assert calls == ["en+m3", "en+f3"]
    shot = story.shots[0]
    assert shot.cinema
    _, clip, _ = compile_take(story, shot, 1, shot.frames)
    sample, _, _ = compile_take(story, shot, 17, 1)
    poses = clip.sample(17)
    single = {p.id: p.transform for p in sample.objects}
    for key in [
        "Pip.earL",
        "Pip.ribbon",
        "sky1.puff0",
        "sparkle1.glint",
        "grass1.blade0",
    ]:
        assert poses[key] == single[key]
        assert poses[key] != clip.sample(3)[key]
    plan.voices["Ghost"] = plan.voices["Pip"]
    with pytest.raises(ValueError, match="Unknown actor"):
        direct(plan, kit, tmp_path)
    plan.studio = False
    with pytest.raises(ValueError, match="Cinema requires"):
        direct(plan, kit, tmp_path)


def test_closure_between_frame_centres():
    line = Line(
        speaker="Mia",
        actor="Mia",
        start=1,
        end=20,
        text="apa",
        phonemes=[
            dict(ms=0, phone="a"),
            dict(ms=45, phone="p"),
            dict(ms=53, phone="a"),
        ],
    )
    assert mouth([line], 2)[0] > 0
    assert mouth([line], 2, True) == (0, 0)
    assert mouth([line], 3, True)[0] > 0


def test_prop_sound_timing():
    settings = Score(foley=1, steps=0, ambience=0, music=0)
    blank = bytearray(16000)
    event = [dict(type="give", start=5, end=9)]
    data = mix(blank, 8000, settings, [], [], event)
    assert data[:4000] == blank[:4000] and any(data[4000:])
    assert mix(blank, 8000, settings, [], [], event) == data
    assert not any(mix(blank, 8000, settings, [], []))


def test_shadow_focus_and_switch_back():
    camera = dict(position=[1.0, -6.0, 2.0], target=[0.0, 0.0, 0.6], lens_mm=42)
    scene = {
        "sphere": [[0, 0, 0.5, 0, 0, 0, 1, 1, 1, 0.7, 0.5, 0.3, 0.8, 0]],
        "box": [[0, 0, -0.1, 0, 0, 0, 8, 8, 0.2, 0.4, 0.7, 0.45, 0.7, 0]],
    }
    try:
        with renderer(320, 2) as gpu:
            args = (scene, camera, [0.5, 0.7, 0.95])
            legacy = gpu.draw(*args, studio=True)
            cinema = gpu.draw(*args, studio=True, cinema=True)
            assert cinema != legacy and len(cinema) == 320 * 180 * 3
            assert gpu.draw(*args, studio=True) == legacy
            assert gpu.draw(*args, studio=True, cinema=True) == cinema
            assert gpu.ctx.error == "GL_NO_ERROR"
    except RenderError as exc:
        if "unavailable" in str(exc):
            pytest.skip(str(exc))
        raise

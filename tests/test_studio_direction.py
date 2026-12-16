from pathlib import Path
import json
from math import dist
import pytest
from pydantic import ValidationError
from kae.character.creator import Cast, create
from kae.story import Kit, Story
from kae.story.plan import Plan, direct, travel
from kae.story.compile import compile_take
from kae.story.review import motion_issues
from kae.story.score import Score, mix

EX = Path(__file__).parents[1] / "examples"


@pytest.fixture
def cast():
    kit = Kit.model_validate_json((EX / "workshop.json").read_text())
    return create(kit, Cast.model_validate_json((EX / "cast.json").read_text()))


def plan(kit, tmp_path, run=False):
    spec = json.loads((EX / "studio.json").read_text())
    spec["actions"] = [a for a in spec["actions"] if a["type"] != "say"]
    if run:
        spec["actions"][0]["gait"] = "run"
    return direct(Plan.model_validate(spec), kit, tmp_path)


def test_creation(cast):
    assert len(cast.assets["maple"].parts) > len(cast.assets["walker"].parts)
    assert any("tuft" in p.groups for p in cast.assets["sable"].parts)
    assert not any("tuft" in p.groups for p in cast.assets["walker"].parts)
    recipe = Cast.model_validate_json((EX / "cast.json").read_text())
    recipe.id = "another"
    recipe.cast[0].id = "next"
    recipe.cast[0].template = "maple"
    with pytest.raises(ValueError, match="original"):
        create(cast, recipe)


def test_running_and_easing(cast, tmp_path):
    plain = travel([(0, 0), (1, 0)], 10)
    smooth = travel([(0, 0), (1, 0)], 10, True)
    assert smooth[0][0] < plain[0][0] and smooth[-1] == plain[-1]
    story, steps = plan(cast, tmp_path, True)
    assert steps[0]["end"] < 56
    assert any(p.action == "kae-run" for p in story.shots[0].objects["pip"].plays)
    assert (tmp_path / "mix.wav").exists()


def test_posture_crop_and_tip(cast, tmp_path):
    story, _ = plan(cast, tmp_path)
    shot = story.shots[0]
    _, clip, _ = compile_take(story, shot, 1, shot.frames)
    tracks = {t.object_id: t for t in clip.tracks}
    for f in [10, 65, 70, 80]:
        crop, _, _ = compile_take(story, shot, f, 1)
        pose = {p.id: p.transform for p in crop.objects}
        for k in ["pip.foreR", "pip.digitR0", "pip.hip", "pip.lock1", "pip.shoeL"]:
            assert pose[k].position == pytest.approx(tracks[k]._sample(f).position)
        assert pose["pip.foreR"].apply((0, 0, -0.5)) == pytest.approx(
            pose["pip.armR"].position
        )
        assert dist(pose["pip.digitR0"].position, pose["pip.armR"].position) < 0.18
        assert pose["pip.upperR"].apply((0, 0, -0.5)) == pytest.approx(
            pose["pip.foreR"].apply((0, 0, 0.5))
        )
    assert (
        tracks["pip.hip"]._sample(72).position[2]
        < tracks["pip.hip"]._sample(56).position[2]
    )


def test_physics_crop_and_conflicts():
    data = json.loads((EX / "studio-impact.json").read_text())
    story = Story.model_validate(data)
    shot = story.shots[0]
    _, clip, _ = compile_take(story, shot, 1, 72)
    crop, _, _ = compile_take(story, shot, 27, 1)
    pose = clip.sample(27)
    for obj in crop.objects:
        if obj.id in pose:
            assert obj.transform == pose[obj.id]
    assert pose["two.ball"].position[0] != 0
    assert not motion_issues(story, shot)
    data["shots"][0]["physics"]["bodies"] *= 2
    with pytest.raises(ValidationError):
        Story.model_validate(data)


def test_sound_reproducible_and_ducked():
    source = bytearray(22050 * 2)
    spec = Score()
    a = mix(source, 22050, spec, [], [5])
    b = mix(source, 22050, spec, [dict(start=1, end=24)], [5])
    assert a == mix(source, 22050, spec, [], [5]) and len(a) == len(source)
    assert sum(v * v for v in memoryview(b).cast("h")) < sum(
        v * v for v in memoryview(a).cast("h")
    )

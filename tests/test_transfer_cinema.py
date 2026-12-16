"""Verify Cinema handoffs and pose sampling without a render device."""

import json
from pathlib import Path

import pytest

from kae.character.creator import Cast, create
from kae.story import Kit, Story
from kae.story.compile import compile_take
from kae.story.plan import Plan, direct

EXAMPLES = Path(__file__).parents[1] / "examples"


def _poses(story: Story, start: int, count: int):
    scene, clip, _ = compile_take(story, story.shots[0], start, count)
    base = {solid.id: solid.transform for solid in scene.objects}

    def at(frame: int):
        return base | clip.sample(frame - start + 1)

    return at


def test_transfer_zero_approach_is_continuous_only_in_cinema():
    kit = json.loads((EXAMPLES / "workshop.json").read_text())
    spec = kit | json.loads((EXAMPLES / "exchange.json").read_text())
    spec.pop("name")
    shot = spec["shots"][0]
    second = shot["grips"][1]
    second["approach"] = 0
    start = second["start"]
    legacy = Story.model_validate(spec)
    shot.update(cinema=True, studio=True)
    cinema = Story.model_validate(spec)
    old = _poses(legacy, 1, legacy.shots[0].frames)
    new = _poses(cinema, 1, cinema.shots[0].frames)
    assert old(start)["gift.fruit"] != old(start - 1)["gift.fruit"]
    assert new(start)["gift.fruit"] == new(start - 1)["gift.fruit"]
    assert new(start + 2)["gift.fruit"] != new(start)["gift.fruit"]
    for frame in (start + 6, start + 7):
        pose = new(frame)
        hand = pose["right.armL"].model_copy()
        hand.scale = [cinema.shots[0].objects["right"].size] * 3
        assert pose["gift.fruit"].position == pytest.approx(
            hand.apply(tuple(second["offset"]))
        )
    for frame in (start, start + 2, start + 7):
        cropped = _poses(cinema, frame, 1)
        for part in ("gift.fruit", "gift.leaf", "left.armR", "right.armL"):
            assert cropped(frame)[part] == new(frame)[part]


def test_cinema_arm_chain_continues_without_gesture_cues(tmp_path):
    kit = Kit.model_validate_json((EXAMPLES / "workshop.json").read_text())
    cast = Cast.model_validate_json((EXAMPLES / "cast.json").read_text())
    pack = create(kit, cast)
    data = json.loads((EXAMPLES / "studio.json").read_text())
    data["actions"] = data["actions"][:1]
    data["cinema"] = True
    story, _ = direct(Plan.model_validate(data), pack, tmp_path)
    shot = story.shots[0]
    shot.objects["pip"].gestures = []
    pose = _poses(story, 1, shot.frames)(14)
    cropped = _poses(story, 14, 1)(14)
    upper = pose["pip.upperR"]
    fore = pose["pip.foreR"]
    palm = pose["pip.armR"]
    assert upper.apply((0, 0, -0.5)) == pytest.approx(fore.apply((0, 0, 0.5)))
    assert fore.apply((0, 0, -0.5)) == pytest.approx(palm.position)
    for part in ("pip.upperR", "pip.foreR", "pip.armR", "pip.digitR0"):
        assert cropped[part] == pose[part]

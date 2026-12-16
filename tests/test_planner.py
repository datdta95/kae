"""Planner acceptance and regression cases, independent of the render device."""

from pathlib import Path
from ctypes.util import find_library
import json
import wave

import pytest
from pydantic import ValidationError
from kae.story import Story, Kit
from kae.story.plan import Plan, direct, publish
from kae.story.compile import compile_take
from kae.story.review import motion_issues, review
from kae.core.project import Conflict

EX = Path(__file__).parents[1] / "examples"


@pytest.fixture
def kit():
    return Kit.model_validate_json((EX / "workshop.json").read_text())


@pytest.fixture
def request_data():
    data = json.loads((EX / "errand.json").read_text())
    data["actions"] = [s for s in data["actions"] if s["type"] != "say"]
    return data


def build(data, kit, root):
    return direct(Plan.model_validate(data), kit, root)


def test_compilation_and_crop(kit, request_data, tmp_path):
    story, events = build(request_data, kit, tmp_path)
    shot = story.shots[0]
    assert len(events[0]["path"]) > 2
    assert len(shot.objects) == 19 and len(shot.movie.camera_keys) > 2
    assert shot.grips[0].end + 1 == shot.grips[1].start
    assert not motion_issues(story, shot)
    _, clip, _ = compile_take(story, shot, 1, shot.frames)
    tracks = {t.object_id: t for t in clip.tracks}
    assert tracks["pip.digitR1"]._sample(95).rotation_deg[0] == pytest.approx(38)
    assert tracks["pip.digitR1"]._sample(shot.frames).rotation_deg[0] == pytest.approx(
        0
    )
    for frame in [35, 68, shot.grips[1].start + 1, shot.frames]:
        scene, _, _ = compile_take(story, shot, frame, 1)
        for p in scene.objects:
            if p.id in tracks:
                assert tracks[p.id]._sample(frame).position == pytest.approx(
                    p.transform.position
                )


def test_release_pick_another_and_drop(kit, request_data, tmp_path):
    request_data["objects"]["two"] = dict(asset="apple", position=[-1.5, 0, 0.9])
    request_data["actions"] += [
        dict(type="pick_up", target="two"),
        dict(type="drop", object="two", frames=48, restitution=0.2),
    ]
    story, _ = build(request_data, kit, tmp_path)
    shot = story.shots[0]
    assert len(shot.grips) == 3
    scene, _, _ = compile_take(story, shot, shot.frames, 1)
    assert next(o for o in scene.objects if o.id == "two.fruit").transform.position[
        2
    ] == pytest.approx(0.14)


def test_short_walk(kit, request_data, tmp_path):
    request_data["actions"] = [
        dict(type="walk_to", target="table", frames=4, stop=3.05)
    ]
    story, _ = build(request_data, kit, tmp_path)
    for limb in story.shots[0].objects["pip"].controls.limbs:
        assert limb.goal(1)[2] == 0 and limb.goal(4)[2] == 0


@pytest.mark.parametrize(
    "case",
    [
        "obstacle",
        "recipient",
        "missing",
        "duration",
        "duplicate",
        "unheld",
        "busy",
        "far",
    ],
)
def test_invalid_plan(case, kit, request_data, tmp_path):
    data = request_data
    if case == "obstacle":
        data["objects"]["rock"]["position"] = [-3.1, 0, 0]
    if case == "recipient":
        data["actions"][-1]["to"] = "apple"
    if case == "missing":
        data["actor"] = "none"
    if case == "duration":
        data["actions"][0]["frames"] = 480
    if case == "duplicate":
        data["environment"] *= 2
    if case == "unheld":
        data["actions"] = data["actions"][-1:]
    if case == "busy":
        data["actions"].insert(2, dict(type="pick_up", target="rock"))
    if case == "far":
        data["actions"] = data["actions"][1:]
    with pytest.raises(ValueError):
        publish(tmp_path, Plan.model_validate(data), kit)
    assert not (tmp_path / "outputs/plans/apple-errand").exists()


def test_plan_published_once(kit, request_data, tmp_path):
    plan = Plan.model_validate(request_data)
    result = publish(tmp_path, plan, kit)
    saved = tmp_path / result["path"]
    story = Story.model_validate_json(saved.read_text())
    with pytest.raises(Conflict):
        publish(tmp_path, plan, kit)
    with pytest.raises(ValueError, match="Render"):
        review(tmp_path, story, "main", 640)


def test_bad_skin_reference(kit):
    data = kit.model_dump()
    data["assets"]["walker"]["soft"] = {"armL": "missing"}
    with pytest.raises(ValidationError):
        Kit.model_validate(data)


@pytest.mark.skipif(not find_library("espeak-ng"), reason="Optional eSpeak NG")
def test_bilingual_phonemes(kit, tmp_path):
    data = Plan.model_validate_json((EX / "errand.json").read_text())
    receipt = publish(tmp_path, data, kit)
    story = Story.model_validate_json((tmp_path / receipt["path"]).read_text())
    assert [line.actor for line in story.shots[0].dialogue] == ["pip", "mia"]
    for line in story.shots[0].dialogue:
        assert len(line.phonemes) > 4
        assert line.phonemes[-1].ms <= (line.end - line.start + 1) * 1000 / 24
    with wave.open(str(tmp_path / story.soundtrack), "rb") as source:
        assert source.getnframes() == source.getframerate() * receipt["frames"] // 24

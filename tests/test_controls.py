import json
from pathlib import Path
import pytest
from pydantic import ValidationError
from kae.story import Story
from kae.story.compile import compile_take

EXAMPLES = Path(__file__).parents[1] / "examples"


@pytest.fixture
def spec():
    return json.loads((EXAMPLES / "contact.json").read_text())


def sampler(data, start=1, count=96):
    story = Story.model_validate(data)
    scene, clip, _ = compile_take(story, story.shots[0], start, count)
    rest = {o.id: o.transform for o in scene.objects}
    tracks = {t.object_id: t for t in clip.tracks}

    def at(id, f):
        return tracks[id]._sample(f - start + 1) if id in tracks else rest[id]

    return at


def test_contact_and_joint_continuity(spec):
    at = sampler(spec)
    for actor, size in [("left", 1), ("right", 0.73)]:
        for f in range(1, 97):
            for side in ("L", "R"):
                foot = at(actor + ".shoe" + side, f)
                shin = at(actor + ".shin" + side, f)
                thigh = at(actor + ".thigh" + side, f)
                assert shin.apply((0, 0, -0.5)) == pytest.approx(foot.position)
                assert shin.apply((0, 0, 0.5)) == pytest.approx(
                    thigh.apply((0, 0, -0.5))
                )
                assert shin.scale[2] == pytest.approx(0.52 * size)
                if side == "L" or f <= 30:
                    assert foot.position == pytest.approx(
                        at(actor + ".shoe" + side, 1).position
                    )
                    assert foot.position[2] == pytest.approx(0.11 * size)
        assert at(actor + ".shoeR", 42).position[2] == pytest.approx(0.31 * size)


def test_gaze_and_window(spec):
    at = sampler(spec)
    assert at("left.shell", 20).rotation_deg[2] == pytest.approx(30)
    assert at("right.shell", 20).rotation_deg[2] == pytest.approx(-30)
    assert at("right.shell", 20).rotation_deg[0] < 0
    assert at("left.shell", 1).rotation_deg == [0, 0, 0]
    assert at("left.shell", 70).rotation_deg[0] > 0
    shot = spec["shots"][0]
    shot["objects"] = dict(reversed(list(shot["objects"].items())))
    mid = sampler(spec, 24, 42)
    for k in ("left.shoeR", "right.thighR", "left.eyeL", "right.visor"):
        for f in range(24, 66):
            assert mid(k, f) == at(k, f)


@pytest.mark.parametrize("animal", ["frog", "cat", "zebra"])
def test_plant_on_existing_kit(animal):
    spec = json.loads((EXAMPLES / "animals-nine.json").read_text())
    spec.pop("name")
    shot = json.loads((EXAMPLES / "contact.json").read_text())["shots"][0]
    actor = dict(
        asset=animal,
        position=[1, 0, 0.4],
        size=0.8,
        plays=[dict(action="kae-walk", end=25)],
        controls=dict(plants=[dict(group="legL", start=2, end=24, ground=0.2)]),
    )
    shot["objects"] = {"friend": actor}
    spec["shots"] = [shot]
    at = sampler(spec, 1, 25)
    parts = [p for p in spec["assets"][animal]["parts"] if "legL" in p["groups"]]
    from kae.scene.geometry import primitive

    for f in (2, 7, 16, 24):
        feet = [at("friend." + p["id"], f) for p in parts]
        assert min(
            t.apply(v)[2]
            for t, p in zip(feet, parts)
            for v in primitive(p["primitive"])[0]
        ) == pytest.approx(0.2)
        for p, t in zip(parts, feet):
            assert t.position[:2] == pytest.approx(
                at("friend." + p["id"], 2).position[:2]
            )


@pytest.mark.parametrize(
    "error",
    ["cycle", "missing", "overlap", "late", "repeat", "ease", "self", "conflict"],
)
def test_validation(spec, error):
    controls = spec["shots"][0]["objects"]["left"]["controls"]
    limb = controls["limbs"][0]
    look = controls["looks"][0]
    if error == "cycle":
        limb["anchor"] = limb["upper"]
    if error == "missing":
        limb["foot"] = "unknown"
    if error == "late":
        limb["goals"][0]["frame"] = 97
    if error == "repeat":
        limb["goals"] *= 2
    if error == "overlap":
        controls["looks"].append(look)
    if error == "ease":
        look["ease"] = 50
    if error == "self":
        look["target"] = "left"
    if error == "conflict":
        controls["plants"] = [dict(group="footL", end=25)]
    with pytest.raises(ValidationError):
        Story.model_validate(spec)


def test_old_placement_serialization():
    old = Story.model_validate_json((EXAMPLES / "kinetic.json").read_text())
    assert "controls" not in old.model_dump()["shots"][0]["objects"]["gauge"]


def test_plant_captures_initial_contact_before_window(spec):
    shot = spec["shots"][0]
    shot["objects"] = {
        "a": dict(
            asset="walker",
            plays=[dict(action="grow", end=25)] * 2,
            controls=dict(plants=[dict(group="footL", start=7, end=25)]),
        )
    }
    spec["actions"]["grow"] = dict(
        group="footL",
        keys=[dict(at=0), dict(at=1, position=[1, 0, 0], scale=[2, 2, 2])],
    )
    at = sampler(spec, 1, 25)
    mid = sampler(spec, 13, 13)
    for f in (13, 19, 25):
        t = mid("a.shoeL", f)
        assert t == at("a.shoeL", f)
        assert t.position[0] == pytest.approx(-0.235 + 0.5)
        assert t.position[2] == pytest.approx(0.11 * (1 + (f - 1) / 24) ** 2)


def test_target_crossing_behind(spec):
    shot = spec["shots"][0]
    shot["objects"] = {
        "a": dict(asset="walker", controls=dict(looks=[dict(target="b", end=25)])),
        "b": dict(
            asset="walker", position=[0, 5, 0], plays=[dict(action="pass", end=25)]
        ),
    }
    spec["actions"]["pass"] = dict(
        keys=[dict(at=0, position=[-1, 0, 0]), dict(at=1, position=[1, 0, 0])]
    )
    at = sampler(spec, 1, 25)
    yaw = [at("a.shell", i).rotation_deg[2] for i in range(1, 26)]
    assert yaw[0] < 0 < yaw[-1]
    assert max(abs(b - a) for a, b in zip(yaw, yaw[1:])) < 2


def test_gaze_aims_from_turn_pivot(spec):
    import math

    shot = spec["shots"][0]
    shot["objects"] = {
        "a": dict(
            asset="walker",
            controls=dict(looks=[dict(target=[0.35, -1, 1.73], end=25, yaw=75)]),
        )
    }
    at = sampler(spec, 1, 25)
    eye = at("a.eyeL", 10)
    other = at("a.eyeR", 10)
    x, y, _ = [(u + v) / 2 for u, v in zip(eye.position, other.position)]
    assert eye.rotation_deg[2] == pytest.approx(
        math.degrees(math.atan2(0.35 - x, 1 + y))
    )

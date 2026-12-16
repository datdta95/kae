"""Integration checks for composited performances and released props."""

from pathlib import Path
import json
import pytest
from pydantic import ValidationError
from kae.story import Story, Play
from kae.story.compile import compile_take
from kae.story.layers import mix_layers
from kae.story.floor import surface
from kae.scene.geometry import Transform, primitive
from kae.character.presets import Performance

EX = Path(__file__).parents[1] / "examples"


@pytest.fixture
def spec():
    kit = json.loads((EX / "workshop.json").read_text())
    kit.pop("name")
    return kit | json.loads((EX / "exchange.json").read_text())


def sample(spec, start=1, count=96):
    story = Story.model_validate(spec)
    scene, clip, _ = compile_take(story, story.shots[0], start, count)
    rest = {s.id: s.transform for s in scene.objects}
    motion = {t.object_id: t for t in clip.tracks}

    def at(k, f):
        return motion[k]._sample(f - start + 1) if k in motion else rest[k]

    return at


def test_floor_and_crossfade(spec):
    story = Story.model_validate(spec)
    floor = surface(story.shots[0], story.assets)
    at = sample(spec)
    assert at("right.hip", 1).position[2] > at("left.hip", 1).position[2]
    for actor in ("left", "right"):
        for side in ("L", "R"):
            foot = at(actor + ".shoe" + side, 1)
            assert min(
                z - floor.height(x, y)
                for x, y, z in map(foot.apply, primitive("sphere")[0])
            ) == pytest.approx(0.0, abs=1e-7)
    for frame in range(40, 57):
        assert at("left.armR", frame).rotation_deg[1] == pytest.approx(60)


def test_grid_and_foot(spec):
    shot = spec["shots"][0]
    shot.pop("floor")
    shot["terrain"] = dict(origin=[-1, -1], spacing=2, heights=[[0.1, 0.1], [0.1, 0.1]])
    at = sample(spec, 1, 1)
    assert at("left.shoeR", 1).position[2] == pytest.approx(0.21)
    assert at("left.hip", 1).position[2] == pytest.approx(1.15)


def test_transfer_release_and_crop(spec):
    shot = spec["shots"][0]
    shot["grips"][-1]["end"] = 64
    spec["actions"]["grow"] = dict(keys=[dict(at=0), dict(at=1, scale=[2, 2, 2])])
    shot["objects"]["gift"]["plays"] = [dict(action="grow", end=96)] * 2
    at = sample(spec)
    assert at("gift.fruit", 42).position == pytest.approx(at("gift.fruit", 43).position)
    assert at("gift.fruit", 64).position == pytest.approx(at("gift.fruit", 96).position)
    assert at("gift.fruit", 42).position[0] < at("gift.fruit", 55).position[0]
    for f in [46, 72]:
        crop = sample(spec, f, 3)
        for k in ("gift.fruit", "gift.leaf", "left.armR", "right.pupilL"):
            assert crop(k, f) == at(k, f)


def test_face_and_speech(spec):
    shot = spec["shots"][0]
    shot["dialogue"] = [
        dict(
            actor="left",
            speaker="A",
            text="Oh",
            start=40,
            end=44,
            phonemes=[dict(ms=0, phone="o")],
        )
    ]
    shot["objects"]["left"]["controls"]["looks"] = []
    at = sample(spec)
    assert (
        at("left.mouth", 42).scale[2]
        > at("left.mouth", 38).scale[2]
        > at("left.mouth", 1).scale[2]
    )
    assert at("left.pupilL", 40).position[0] > at("left.pupilL", 1).position[0]
    assert at("left.browL", 40).position[2] > at("left.browL", 1).position[2]
    assert at("left.jaw", 40).position[2] < at("left.jaw", 1).position[2]


def test_arm_leg_phase(spec):
    asset = Story.model_validate(spec).assets["walker"]
    perf = Performance(asset)
    positions = {p.id: perf.sample("kae-walk", p, 0.25).position for p in asset.parts}
    assert positions["armL"][1] > 0 > positions["shoeL"][1]
    assert positions["armR"][1] < 0 < positions["shoeR"][1]


def test_layer_weight_and_mask(spec):
    play = Play(action="a", end=25, mix=dict(layer="body"))
    assert mix_layers([(play, Transform(scale=[1e-12] * 3))], 4)[0].scale == [1e-12] * 3
    a = Transform(position=[2, 0, 0])
    b = Transform(position=[4, 0, 0])
    assert mix_layers([(play, a), (play, b)], 4)[0].position[0] == 3
    spec["actions"]["raise"] = dict(
        keys=[dict(at=0, position=[0, 0, 1]), dict(at=1, position=[0, 0, 1])]
    )
    actor = spec["shots"][0]["objects"]["left"]
    actor["plays"] = [
        dict(
            action="raise",
            start=2,
            end=20,
            mix=dict(layer="pose", weight=0.5, mask=["armL"]),
        )
    ]
    at = sample(spec)
    assert at("left.armL", 10).position[2] - at("left.armR", 10).position[
        2
    ] == pytest.approx(0.5)
    assert at("left.armL", 21).position == at("left.armL", 1).position


@pytest.mark.parametrize(
    "case", ["mask", "grip", "fade", "floor", "part", "feature", "cycle"]
)
def test_schema_rejects_invalid_data(spec, case):
    shot = spec["shots"][0]
    actor = shot["objects"]["left"]
    if case == "mask":
        actor["plays"][0]["mix"]["mask"] = ["bad"]
    if case == "fade":
        actor["plays"][0]["mix"]["fade_in"] = 55
    if case == "grip":
        shot["grips"][1]["start"] = 42
    if case == "cycle":
        shot["grips"][0]["actor"] = "gift"
    if case == "part":
        shot["grips"][0]["part"] = "bad"
    if case == "floor":
        shot["floor"] = "gift"
    if case == "feature":
        shot["objects"]["gift"]["expressions"] = [dict(end=25, brow=1)]
    with pytest.raises(ValidationError):
        Story.model_validate(spec)


def test_peak_under_middle_of_sole():
    from kae.story.controls import _clearance
    from kae.story.terrain import Terrain
    from kae.scene import Solid

    grid = Terrain(origin=[0, 0], spacing=1, heights=[[0, 0, 0], [0, 1, 0], [0, 0, 0]])
    t = Transform(position=[1, 1, 0.1], scale=[2, 2, 0.2])
    shoe = Solid(
        id="sole", kind="solid", primitive="box", material_id="blue", transform=t
    )
    assert _clearance(grid, shoe, t) == pytest.approx(1.0)


def test_climb_contacts_and_arm_swing(spec):
    spec.update(json.loads((EX / "climb.json").read_text()))
    story = Story.model_validate(spec)
    floor = surface(story.shots[0], story.assets)
    at = sample(spec, 1, 97)
    for side in ("L", "R"):
        previous = None
        for f in range(1, 98):
            foot = at("hiker.shoe" + side, f)
            bottom = min(
                z - floor.height(x, y)
                for x, y, z in map(foot.apply, primitive("sphere")[0])
            )
            assert bottom >= -1e-7
            if bottom < 1e-7:
                if previous:
                    assert foot.position == pytest.approx(previous)
                previous = foot.position
            else:
                previous = None
    assert at("hiker.hip", 97).position[2] > at("hiker.hip", 1).position[2]
    assert at("hiker.armL", 7).rotation_deg[0] > 0 > at("hiker.armR", 7).rotation_deg[0]

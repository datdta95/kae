import json
from pathlib import Path

import pytest

from kae.character.creator import Cast, create
from kae.story import Kit
from kae.story.compile import compile_take
from kae.story.plan import Plan, direct


EXAMPLES = Path(__file__).parents[1] / "examples"


@pytest.fixture
def studio(monkeypatch):
    source = Kit.model_validate_json((EXAMPLES / "workshop.json").read_text())
    recipe = Cast.model_validate_json((EXAMPLES / "cast.json").read_text())
    spec = json.loads((EXAMPLES / "studio.json").read_text())
    spec["objects"]["sable"] = dict(asset="sable", position=[1.8, 0.45, 0])
    monkeypatch.setattr(
        "kae.story.plan.record",
        lambda path, language, text, *args: (
            24000,
            bytes(4 if text == "Oh!" else 64000),
            [dict(ms=0, phone="o")],
        ),
    )
    return create(source, recipe), spec


def test_studio_routes_reactions_and_preserves_grips(studio, tmp_path):
    kit, spec = studio
    first, reply = (a for a in spec["actions"] if a["type"] == "say")
    first.update(listener="mia", pause=12)
    spec["actions"].extend([first, first, reply | {"text": "Oh!", "pause": 0}])
    plan = Plan.model_validate(spec)
    story, events = direct(plan, kit, tmp_path)
    second, _ = direct(plan, kit, tmp_path)
    assert second == story
    shot = story.shots[0]
    pip, mia, sable = (shot.objects[name] for name in ("pip", "mia", "sable"))
    assert sable.controls is None
    assert not sable.expressions
    assert len(shot.grips) == 2

    line = shot.dialogue[0]
    look = next(c for c in pip.controls.looks if c.start == line.start)
    assert (look.target, look.end) == ("mia", line.end + 12)
    assert mia.controls.looks[0].target == "pip"
    assert any(
        p.action == "kae-blink" and line.start < p.start <= line.end for p in mia.plays
    )
    reply = shot.dialogue[1]
    assert any(c.target == "pip" and c.start == reply.start for c in mia.controls.looks)
    listening = [g.bend for g in mia.gestures if g.bend in (3, 5, 7)]
    assert len(set(listening)) >= 2
    assert shot.dialogue[-1].end == events[-1]["end"]
    compile_take(story, shot, 1, shot.frames)


def test_dialogue_without_studio_has_no_automatic_look(studio, tmp_path):
    kit, spec = studio
    spec["studio"] = False
    story, _ = direct(Plan.model_validate(spec), kit, tmp_path)
    assert story.shots[0].objects["mia"].controls is None
    assert not story.shots[0].objects["mia"].gestures


@pytest.mark.parametrize("listener", ["table", "pip", "unknown"])
def test_explicit_listener_must_be_a_different_actor(studio, tmp_path, listener):
    kit, spec = studio
    spec["actions"] = [dict(type="say", text="Hello.", listener=listener)]
    with pytest.raises(ValueError, match="listener requires studio"):
        direct(Plan.model_validate(spec), kit, tmp_path)

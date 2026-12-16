from itertools import product
import json
from math import hypot
from pathlib import Path

from kae.character.creator import Cast, create
from kae.story import Kit
from kae.story.compile import compile_take
from kae.story.plan import Plan, bounds, direct


def test_coverage_frames_cast_and_preserves_grips(tmp_path, monkeypatch):
    examples = Path(__file__).parents[1] / "examples"
    spec = json.loads((examples / "studio.json").read_text())
    kit = create(
        Kit.model_validate_json((examples / "workshop.json").read_text()),
        Cast.model_validate_json((examples / "cast.json").read_text()),
    )
    monkeypatch.setattr(
        "kae.story.plan.record",
        lambda *args: (24000, bytes(64000), [dict(ms=0, phone="o")]),
    )
    legacy, _ = direct(Plan.model_validate(spec), kit, tmp_path)
    spec["camera"] = "coverage"
    spec["actions"][3]["mood"] = "concern"
    plan = Plan.model_validate(spec)
    stage, events = direct(plan, kit, tmp_path)
    assert stage == direct(plan, kit, tmp_path)[0]
    shot = stage.shots[0]
    assert shot.grips == legacy.shots[0].grips
    assert len({key.lens_mm for key in shot.movie.camera_keys}) >= 3
    for event in events[1:]:
        assert (
            next(
                key for key in shot.movie.camera_keys if key.frame == event["start"]
            ).transition
            == "cut"
        )

    for line in shot.dialogue:
        obj = shot.objects[line.actor]
        cue = next(g for g in obj.gestures if line.start <= g.start < line.end)
        assert cue.hand
        assert not any(
            g.actor == line.actor
            and g.part == "arm" + cue.hand
            and g.start <= cue.end
            and cue.start <= g.end
            for g in shot.grips
        )
    assert any(expr.frown > 0 for expr in shot.objects["pip"].expressions)
    _, _, movie = compile_take(stage, shot, 1, shot.frames)
    assert movie["camera"]

    # The handoff uses both cast bounds, with lower body and ears in frame.
    give = next(event for event in events if event["type"] == "give")
    camera = shot.movie.camera_at(give["start"], shot.frames)["camera"]
    x, y, z = camera["position"]
    tx, ty, _ = camera["target"]
    length = hypot(tx - x, ty - y)
    fx, fy = (tx - x) / length, (ty - y) / length
    for name in ("pip", "mia"):
        place = plan.objects[name].model_copy(deep=True)
        if name == "pip":
            place.position[:2] = events[0]["path"][-1]
        lo, hi = bounds(kit, place)
        for px, py, pz in product(*zip(lo, hi)):
            depth = (px - x) * fx + (py - y) * fy
            extent = depth * 18 / camera["lens_mm"]
            assert abs((px - x) * fy - (py - y) * fx) < extent
            assert abs(pz - z) < extent * 9 / 16

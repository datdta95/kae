from pathlib import Path
import json
import wave
import pytest
from kae.story.voice import take
from kae.story import Kit
from kae.story.plan import direct, Plan
from kae.story.compile import compile_take, secondary
from kae.story.preview import _BatchCache
from kae.scene.geometry import Transform
from kae.backends.blender import RenderError

EX = Path(__file__).parents[1] / "examples"


def sound(path: Path, silent: bool = False) -> None:
    with wave.open(str(path), "wb") as out:
        out.setparams((1, 2, 24000, 0, "NONE", ""))
        out.writeframes(
            bytes(2000)
            + (bytes(20000) if silent else b"\x00\x10" * 10000)
            + bytes(2000)
        )


def test_local_voice_blocks_silent_and_missing(tmp_path):
    sound(tmp_path / "empty.wav", True)
    with pytest.raises(ValueError, match="Silent"):
        take(tmp_path, "empty.wav")
    with pytest.raises(RenderError):
        take(tmp_path, "missing.wav")


def test_take_clock_and_instance_cache(tmp_path, monkeypatch):
    sound(tmp_path / "line.wav")
    data = json.loads((EX / "studio.json").read_text())
    data["objects"]["pip"]["asset"] = "walker"
    data["objects"]["mia"]["asset"] = "scout"
    data["actions"] = [dict(type="say", text="Hi", wav="line.wav", pause=6)]
    kit = Kit.model_validate_json((EX / "workshop.json").read_text())

    def fail(*args, **kwargs):
        pytest.fail("Unexpected speech synthesis")

    monkeypatch.setattr("kae.story.plan.record", fail)
    story, _ = direct(Plan.model_validate(data), kit, tmp_path)
    shot = story.shots[0]
    assert shot.frames == 20 and shot.dialogue[0].end == 14
    assert [m.phone for m in shot.dialogue[0].phonemes][:3] == ["_", "a", "_"]
    scene, clip, _ = compile_take(story, shot, 1, shot.frames)
    cache = _BatchCache(scene, clip)
    for f in (2, 8, 19, 1):
        rows = cache.sample(f)
        poses = clip.sample(f)
        for kind, group in rows.items():
            parts = [p for p in scene.objects if p.primitive == kind]
            for part, row in zip(parts, group, strict=True):
                t = poses.get(part.id, part.transform)
                assert row[:9] == t.position + t.rotation_deg + t.scale


def test_weather_absolute_time_and_independent_vectors():
    source = Transform()
    for role in ("hover", "rain"):
        a, b, c = [source.snapshot() for _ in range(3)]
        for t, frame in ((a, 18), (b, 18), (c, 19)):
            secondary(t, {role}, "node", 1, 3, frame)
        assert a == b and a != c
    assert source == Transform()


def test_layered_variants_and_preset_cache():
    from kae.character.creator import create, Cast

    recipe = Cast.model_validate_json((EX / "velvet.json").read_text())
    source = Kit.model_validate_json((EX / "workshop.json").read_text())
    upgraded = create(source, recipe)
    for role in recipe.cast:
        parts = upgraded.assets[role.id].parts
        ids = {p.id for p in parts}
        assert {"fringe0", "downR0", "downL0"} <= ids
        assert len(parts) == len(ids)
        role.layered = False
    plain = create(source, recipe)
    assert all(not p.id.startswith("down") for p in plain.assets["maple"].parts)


def test_daylight_is_part_of_frame_key():
    from kae.backends.opengl import renderer

    try:
        with renderer(160, 1) as gpu:
            batches = {"sphere": [[0, 0, 0.5, 0, 0, 0, 1, 1, 1, 1, 0.7, 0.4, 0.6, 0]]}
            camera = dict(position=[0.0, -5.0, 1.0], target=[0.0, 0.0, 0.5], lens_mm=42)
            args = (batches, camera, [0.3, 0.5, 0.8], True, True)
            day = gpu.draw(*args)
            assert gpu.draw(*args, daylight="night") != day
            assert gpu.draw(*args) == day
    except RenderError as exc:
        if "unavailable" in str(exc):
            pytest.skip(str(exc))
        raise


def test_delivery_clock_catches_join_with_duplicate_pts():
    from scripts.checks.dub_review import frame_clock

    pts = [round(i / 24, 3) for i in range(7200)]
    assert frame_clock(pts, 7200)
    pts[360] = pts[359]
    assert not frame_clock(pts, 7200)

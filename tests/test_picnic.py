import json
from pathlib import Path
import pytest
from examples.picnic import write
from kae.character.creator import Cast, create
from kae.story import Kit
from kae.story.plan import Plan, direct
from kae.story.compile import compile_take


def test_both_editions_have_distinct_lines_and_same_blocking(tmp_path: Path):
    write(tmp_path)

    def read(language: str, scene: int) -> Plan:
        return Plan.model_validate_json(
            (tmp_path / f"picnic-{language}-{scene}.json").read_text()
        )

    for scene in range(1, 4):
        en, vi = read("en", scene), read("vi", scene)
        assert en.objects == vi.objects
        for a, b in zip(en.actions, vi.actions, strict=True):
            if a.type == "say":
                assert a.text != b.text and a.language == "en" and b.language == "vi"
                assert a.speaker == b.speaker
            else:
                assert a == b
    with pytest.raises(FileExistsError):
        write(tmp_path)


def test_knee_tracks_leg_and_legacy_cast_keeps_visor(tmp_path: Path):
    write(tmp_path)
    kit = Kit.model_validate_json((tmp_path / "orchard.json").read_text())
    request = Cast.model_validate_json((tmp_path / "grove.json").read_text())
    request.cast[1].face = "visor"
    cast = create(kit, request)

    def parts(role: str) -> dict:
        return {p.id: p for p in cast.assets[role].parts}

    assert "nose" in parts("pipkin") and "sparkL" in parts("pipkin")
    assert (
        "nose" not in parts("maple") and parts("maple")["visor"].material_id == "dark"
    )
    spec = json.loads((tmp_path / "picnic-en-1.json").read_text())
    spec["actions"] = spec["actions"][:1]
    story, _ = direct(Plan.model_validate(spec), cast, tmp_path)
    shot = story.shots[0]
    _, clip, _ = compile_take(story, shot, 1, shot.frames)
    for f in [1, 13, shot.frames]:
        pose = clip.sample(f)
        for side in ("L", "R"):
            knee = pose["Pip.knee" + side].position
            assert knee == pytest.approx(pose["Pip.shin" + side].apply((0, 0, 0.5)))
            assert knee == pytest.approx(pose["Pip.thigh" + side].apply((0, 0, -0.5)))

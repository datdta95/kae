import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from kae.character import Character

EXAMPLE = Path(__file__).resolve().parents[1] / "examples/character.json"


@pytest.fixture
def dna() -> dict:
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


def test_example_produces_deterministic_appearance(dna: dict) -> None:
    character = Character.model_validate(dna)
    written = Character.model_validate_json(character.model_dump_json())
    assert character == written
    assert character.appearance() == written.appearance()
    assert character.id == "character_ada"
    assert character.expressions == ("neutral", "smile")
    assert character.animation_clips == ()

    appearance = character.appearance()
    parts = {part.id: part for part in appearance}
    assert len(parts) == len(appearance) == 12
    assert {part.primitive for part in appearance} == {"box", "sphere"}
    assert all(all(size > 0 for size in part.size) for part in appearance)
    assert all(all(0 <= value <= 1 for value in part.color) for part in appearance)
    assert parts["head"].position[2] + parts["head"].size[2] / 2 == pytest.approx(1.2)
    assert parts["left_leg"].position[2] - parts["left_leg"].size[2] / 2 == 0
    assert parts["left_eye"].position[0] == -parts["right_eye"].position[0]
    assert parts["left_iris"].position[1] < parts["left_eye"].position[1] < 0


def test_optional_face_parts_can_be_omitted(dna: dict) -> None:
    dna["facial_features"] = {"nose_size": None, "mouth_width": None}
    appearance = Character.model_validate(dna).appearance()
    assert {part.id for part in appearance}.isdisjoint({"nose", "mouth"})


def test_identity_ignores_description_but_detects_visual_changes(dna: dict) -> None:
    original = Character.model_validate(dna)
    dna["colors"]["head"] = dna["colors"]["head"].upper()
    dna["personality"]["traits"] = ["adventurous"]
    dna["animation_clips"] = ["idle"]
    equivalent = Character.model_validate(dna)
    equivalent.validate_identity(original)
    assert original.identity_signature() == equivalent.identity_signature()

    dna["eyes"]["iris"] = "#000000"
    changed = Character.model_validate(dna)
    assert changed.appearance() != original.appearance()
    with pytest.raises(ValueError, match="visual identity differs"):
        changed.validate_identity(original)

    dna["id"] = "another_character"
    with pytest.raises(ValueError, match="expected character ID"):
        Character.model_validate(dna).validate_identity(original)


@pytest.mark.parametrize(
    ("path", "value", "location"),
    [
        (("schema_version",), 1, ("schema_version",)),
        (("schema_version",), 2.0, ("schema_version",)),
        (("id",), "   ", ("id",)),
        (("name",), 14, ("name",)),
        (("proportions", "height"), "1.2", ("proportions", "height")),
        (("proportions", "height"), float("inf"), ("proportions", "height")),
        (("proportions", "head_height"), 0.75, ("proportions",)),
        (("proportions", "arm_length"), 0.6, ("proportions",)),
        (("colors", "head"), "orange", ("colors", "head")),
        (("eyes", "separation"), 0.1, ("eyes",)),
        (("eyes", "size"), 0.9, ("eyes",)),
        (("facial_features", "mouth_width"), -1, ("facial_features", "mouth_width")),
        (("personality", "unknown"), 1, ("personality", "unknown")),
        (("expressions",), ["smile", " smile "], ("expressions",)),
        (("animation_clips",), ["  "], ("animation_clips", 0)),
    ],
)
def test_invalid_character_dna(
    dna: dict, path: tuple[str, ...], value: object, location: tuple[str | int, ...]
) -> None:
    node = dna
    for key in path[:-1]:
        node = node[key]
    node[path[-1]] = value
    with pytest.raises(ValidationError) as exc:
        Character.model_validate(dna)
    assert exc.value.errors()[0]["loc"] == location


@pytest.mark.parametrize(
    "key,value",
    [("height", 5e-324), ("height", 1.7976931348623157e308), ("head_width", 5e-324)],
)
def test_unrepresentable_geometry(dna, key, value):
    dna["proportions"][key] = value
    with pytest.raises(ValidationError):
        Character.model_validate(dna)

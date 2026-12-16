import pytest
from kae.core.validation import Definition, Invalid, Project, decode, validate
from uuid import uuid4


@pytest.mark.parametrize(
    "change",
    [
        {"config": {"seed": True}},
        {"config": {"other": 3}},
        {"schema_version": 2},
        {"title": " "},
        {"project_id": "wrong"},
        {"name": "../out"},
    ],
)
def test_contract(change):
    data = dict(
        schema_version=1,
        project_id=str(uuid4()),
        name="demo",
        revision=1,
        title="Đồ chơi",
    )
    with pytest.raises(Invalid) as err:
        validate(Project, data | change, "episode.json")
    assert err.value.pointer.startswith("/" + next(iter(change)))


def test_definition():
    assert (
        validate(
            Definition, dict(schema_version=1, id="01", name="Máy"), "machine.json"
        ).id
        == "01"
    )
    with pytest.raises(Invalid, match="line 1"):
        decode("{", "input")

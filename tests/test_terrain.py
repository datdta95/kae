from math import hypot

import pytest
from pydantic import ValidationError

from kae.story.terrain import Terrain


def test_interpolate_translated_grid() -> None:
    terrain = Terrain.model_validate_json(
        '{"origin":[-1,4],"spacing":2,"heights":[[0,4,8],[8,16,24]]}'
    )
    assert terrain.height(0, 5) == pytest.approx(7.0)
    assert terrain.height(2, 5) == pytest.approx(13.0)
    assert terrain.height(3, 6) == 24.0
    length = hypot(3, 5, 1)
    assert terrain.normal(0, 5) == pytest.approx((-3 / length, -5 / length, 1 / length))


def test_clamp_outside_grid() -> None:
    terrain = Terrain(origin=[0, 0], spacing=2, heights=[[0, 4], [8, 16]])
    assert terrain.height(-5, 1) == pytest.approx(4)
    assert terrain.height(10, -5) == 4.0
    assert terrain.normal(10, -5) == (0.0, 0.0, 1.0)
    length = hypot(4, 1)
    assert terrain.normal(-5, 1) == pytest.approx((0.0, -4 / length, 1 / length))


@pytest.mark.parametrize(
    ("heights", "height", "normal"),
    [
        ([[3]], 3.0, (0, 0, 1)),
        ([[0, 2]], 1.0, (-1, 0, 1)),
        ([[0], [2]], 1.0, (0, -1, 1)),
    ],
)
def test_degenerate_axes(
    heights: list[list[int]], height: float, normal: tuple
) -> None:
    terrain = Terrain(origin=[0, 0], spacing=2, heights=heights)
    assert terrain.height(1, 1) == height
    assert terrain.normal(1, 1) == pytest.approx(
        tuple(component / hypot(*normal) for component in normal)
    )


@pytest.mark.parametrize(
    "updates",
    [
        {"heights": []},
        {"heights": [[]]},
        {"heights": [[0, 2], [1]]},
        {"heights": [[float("inf")]]},
        {"origin": [0]},
        {"spacing": 0},
        {"spacing": -1},
        {"spacing": float("inf")},
    ],
)
def test_reject_invalid_terrain(updates: dict) -> None:
    fields = {"origin": [0, 0], "spacing": 1, "heights": [[0]]}
    with pytest.raises(ValidationError):
        Terrain.model_validate(fields | updates)


def test_reject_nonfinite_queries() -> None:
    terrain = Terrain(origin=[0, 0], spacing=1, heights=[[0]])
    with pytest.raises(ValueError, match="finite"):
        terrain.height(float("nan"), 0)
    with pytest.raises(ValueError, match="finite"):
        terrain.normal(0, float("inf"))

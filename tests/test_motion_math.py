from math import dist, sqrt

import pytest

from kae.story.motion_math import fall, route


def test_direct_route_and_zero_distance() -> None:
    assert route((0, 0), (10, 0), [(2, 3, 6, 5)], 0.5) == [(0, 0), (10, 0)]
    assert route((0, 0), (0, 0), [], 0) == [(0, 0), (0, 0)]


def test_expanded_obstacle_detour_follows_shortest_boundary() -> None:
    result = route((0, 0), (8, 0), [(3, -1, 5, 4)], 0.5)
    assert result == [(0, 0), (2.5, -1.5), (5.5, -1.5), (8, 0)]
    assert sum(dist(a, b) for a, b in zip(result, result[1:])) == pytest.approx(
        3 + 2 * sqrt(2.5**2 + 1.5**2)
    )


def test_corner_touch_and_overlapping_obstacles() -> None:
    assert route((0, 2), (8, 2), [(3, -1, 5, 2)], 0) == [(0, 2), (8, 2)]
    obstacles = [(2, -1, 6, 1), (3, -2, 5, 2)]
    result = route((0, 0), (8, 0), obstacles, 0)
    assert result == route((0, 0), (8, 0), obstacles[::-1], 0)
    assert len(result) >= 4
    for start, end in zip(result, result[1:]):
        for step in range(101):
            x, y = (a + step / 100 * (b - a) for a, b in zip(start, end))
            assert not any(
                left < x < right and bottom < y < top
                for left, bottom, right, top in obstacles
            )


def test_destination_enclosed_by_obstacles() -> None:
    walls = [(0, 0, 4, 1), (0, 3, 4, 4), (0, 0, 1, 4), (3, 0, 4, 4)]
    with pytest.raises(ValueError, match="No route"):
        route((-2, 2), (2, 2), walls, 0)


@pytest.mark.parametrize(
    ("end", "obstacles", "radius"),
    [
        ((5, 5), [(2, 2, 6, 6)], 0),
        ((1.9, 3), [(2, 2, 6, 6)], 0.2),
        ((5, 5), [(2, 2, 1, 6)], 0),
        ((5, 5), [], -1),
        ((float("nan"), 5), [], 0),
    ],
)
def test_route_reports_invalid_endpoints_and_bounds(end, obstacles, radius) -> None:
    with pytest.raises(ValueError):
        route((0, 0), end, obstacles, radius)


def test_fall_hits_floor_without_tunneling() -> None:
    assert fall(5, 0, gravity=10) == 5
    assert fall(5, 0.5, gravity=10) == pytest.approx(3.75)
    assert fall(5, 1, gravity=10) == pytest.approx(0)
    assert fall(5, 2, gravity=10) == 0


def test_damped_bounces_at_known_apices() -> None:
    assert fall(5, 1.5, restitution=0.5, gravity=10) == pytest.approx(1.25)
    assert fall(5, 2.25, restitution=0.5, gravity=10) == pytest.approx(0.3125)
    assert fall(5, 3, restitution=0.5, gravity=10) == pytest.approx(0)
    assert fall(5, 99, restitution=0.5, gravity=10) == 0


def test_elastic_bounces_repeat_after_many_impacts() -> None:
    assert fall(5, 2, restitution=1, gravity=10) == pytest.approx(5)
    assert fall(5, 3, restitution=1, gravity=10) == pytest.approx(0)
    assert fall(5, 10000, restitution=1, gravity=10) == pytest.approx(5, abs=1e-8)


@pytest.mark.parametrize(
    "params",
    [
        (-1, 0, 0, 10),
        (1, -1, 0, 10),
        (1, 0, 1.1, 10),
        (1, 0, -0.1, 10),
        (1, 0, 0, 0),
        (1, float("inf"), 0, 10),
    ],
)
def test_fall_rejects_invalid_inputs(params) -> None:
    with pytest.raises(ValueError):
        fall(*params)

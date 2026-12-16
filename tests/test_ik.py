from math import dist, inf, nan, sqrt

import pytest

from kae.character.ik import solve_two_bone


@pytest.mark.parametrize("sign", [-1, 1])
def test_reachable_target_and_pole_in_three_dimensions(sign):
    root = (3.0, 4.0, 5.0)
    target = (4.0, 5.0, 5.0)
    pole = (7.0, 8.0, 5.0 + sign * 2.0)

    knee, end = solve_two_bone(root, target, pole, 1.0, 1.0)

    assert end == target
    assert knee == pytest.approx((3.5, 4.5, 5.0 + sign * sqrt(0.5)))
    assert dist(root, knee) == pytest.approx(1.0)
    assert dist(knee, end) == pytest.approx(1.0)


@pytest.mark.parametrize(
    "target,upper,lower,knee_z,end_z",
    [
        ((0.0, 0.0, 6.0), 3.0, 1.0, 3.0, 4.0),
        ((0.0, 0.0, 1.0), 3.0, 1.0, 3.0, 2.0),
        ((0.0, 0.0, 1.0), 1.0, 3.0, -1.0, 2.0),
        ((0.0, 0.0, 0.0), 3.0, 1.0, 3.0, 2.0),
        ((0.0, 0.0, 0.0), 1.0, 3.0, -1.0, 2.0),
        ((0.0, 0.0, 0.0), 1.0, 1.0, 1.0, 0.0),
    ],
)
def test_unreachable_or_coincident_target(target, upper, lower, knee_z, end_z):
    root = (0.0, 0.0, 0.0)
    knee, end = solve_two_bone(root, target, (0.0, 0.0, 1.0), upper, lower)

    assert knee == pytest.approx((0.0, 0.0, knee_z))
    assert end == pytest.approx((0.0, 0.0, end_z))
    assert dist(root, knee) == pytest.approx(upper)
    assert dist(knee, end) == pytest.approx(lower)


@pytest.mark.parametrize("pole", [(0.0, 0.0, 0.0), (3.0, 0.0, 0.0)])
def test_collinear_pole_chooses_a_deterministic_perpendicular(pole):
    root = (0.0, 0.0, 0.0)
    target = (1.0, 0.0, 0.0)

    knee, end = solve_two_bone(root, target, pole, 1.0, 1.0)

    assert knee == pytest.approx((0.5, sqrt(0.75), 0.0))
    assert end == target


def test_short_reach_preserves_length_and_pole_orientation():
    root = (0.0, 0.0, 0.0)
    target = (1e-12, 0.0, 0.0)
    knee, end = solve_two_bone(root, target, (0.0, -1.0, 0.0), 1.0, 1.0)

    assert knee == (5e-13, -1.0, 0.0)
    assert end == target


@pytest.mark.parametrize(
    "upper,lower", [(0.0, 1.0), (1.0, -1.0), (inf, 1.0), (1.0, nan)]
)
def test_invalid_lengths_raise_value_error(upper, lower):
    with pytest.raises(ValueError, match="IK"):
        solve_two_bone((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), upper, lower)


def test_invalid_target_raises_value_error():
    with pytest.raises(ValueError, match="finite"):
        solve_two_bone((0.0, 0.0, 0.0), (nan, 0.0, 0.0), (0.0, 0.0, 1.0), 1.0, 1.0)

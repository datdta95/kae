from math import dist

import pytest

from kae.story.dynamics import Body, simulate


def test_elastic_pair_conserves_momentum_and_energy() -> None:
    a = Body(actor="a", radius=0.5, mass=2, velocity=[2, 0, 0], restitution=1)
    b = Body(actor="b", radius=0.5, restitution=1)
    positions = {"a": [-1.0, 0.0, 1.0], "b": [1.0, 0.0, 1.0]}
    frames = simulate([a, b], positions, 25, gravity=0)
    va = (frames["a"][-1][0] - frames["a"][-2][0]) * 24
    vb = (frames["b"][-1][0] - frames["b"][-2][0]) * 24
    assert (va, vb) == pytest.approx((2 / 3, 8 / 3))
    assert a.mass * va + b.mass * vb == pytest.approx(4)
    assert a.mass * va**2 + b.mass * vb**2 == pytest.approx(8)
    assert all(dist(x, y) >= 1 - 1e-9 for x, y in zip(frames["a"], frames["b"]))


def test_fall_bounce_and_rest() -> None:
    ball = Body(actor="ball", radius=0.5, restitution=0.5)
    positions = {"ball": [0.0, 0.0, 3.0]}
    z = [point[2] for point in simulate([ball], positions, 121)["ball"]]
    assert z[0] == 3
    assert z[12] == pytest.approx(3 - 9.81 / 8)
    assert any(b > a for a, b in zip(z, z[1:]))
    assert min(z) == z[-1] == 0.5


def test_rest_order_and_input_stability() -> None:
    a, b = Body(actor="a", radius=1), Body(actor="b", radius=1)
    positions = {"a": [0.0, 0.0, 1.0], "b": [3.0, 0.0, 1.0]}
    expected = {"a": [positions["a"]] * 16, "b": [positions["b"]] * 16}
    assert (
        simulate([a, b], positions, 16) == simulate([b, a], positions, 16) == expected
    )


def test_invalid_starts_and_substep_budget() -> None:
    ball = Body(actor="ball", radius=1)
    with pytest.raises(ValueError, match="unique"):
        simulate([ball, ball], {}, 2)
    with pytest.raises(ValueError, match="center"):
        simulate([ball], {}, 2)
    with pytest.raises(ValueError, match="below the floor"):
        simulate([ball], {"ball": [0, 0, 0]}, 2)
    with pytest.raises(ValueError, match="overlap"):
        simulate(
            [ball, Body(actor="a", radius=1)], {"ball": [0, 0, 1], "a": [1, 0, 1]}, 2
        )
    fast = Body(actor="ball", radius=0.01, velocity=[1e4, 0, 0])
    with pytest.raises(ValueError, match="substep budget"):
        simulate([fast], {"ball": [0, 0, 1]}, 2)

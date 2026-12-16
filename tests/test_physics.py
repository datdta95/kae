"""Deterministic 24 fps rigid-sphere shot simulation."""

from copy import deepcopy

import pytest
from pydantic import ValidationError

from kae.render.physics import Body, apply_physics
from kae.scene import Scene


def _solid(
    identifier: str,
    primitive: str,
    position: list[float],
    scale: list[float],
    *,
    rotation: list[float] | None = None,
) -> dict:
    transform = {"position": position, "scale": scale}
    if rotation is not None:
        transform["rotation_deg"] = rotation
    return {
        "kind": "solid",
        "id": identifier,
        "primitive": primitive,
        "material_id": "matte",
        "transform": transform,
    }


def _scene(*objects: dict) -> Scene:
    return Scene.model_validate(
        {
            "schema_version": 2,
            "id": "stage",
            "name": "Stage",
            "materials": [{"id": "matte", "color": [0.4, 0.3, 0.2]}],
            "objects": list(objects),
        }
    )


def _frames(count: int) -> list[dict]:
    return [
        {"number": 101 + i, "transforms": {}, "camera": {"lens_mm": 32}}
        for i in range(count)
    ]


def _positions(frames: list[dict], target: str = "ball") -> list[list[float]]:
    return [frame["transforms"][target]["position"] for frame in frames]


def test_gravity_rebounds_and_settles_on_floor_at_24_fps() -> None:
    scene = _scene(_solid("ball", "sphere", [0, 0, 3], [1, 1, 1]))
    frames = _frames(145)
    apply_physics(scene, frames, [Body(target="ball", restitution=0.6)])
    z = [position[2] for position in _positions(frames)]
    assert z[0] == 3
    assert z[1] == pytest.approx(3 - 0.5 * 9.81 / 24**2)
    assert min(z) >= 0.5
    bottom = next(
        i for i in range(1, len(z) - 1) if z[i] < z[i - 1] and z[i] < z[i + 1]
    )
    assert max(z[bottom + 1 : bottom + 24]) > 1
    assert z[-5:] == [0.5] * 5
    assert scene.objects[0].transform.position == [0, 0, 3]
    assert all(frame["camera"] == {"lens_mm": 32} for frame in frames)


def test_fast_sphere_bounces_off_thin_box_without_tunneling() -> None:
    scene = _scene(
        _solid("ball", "sphere", [-1, 0, 1], [0.5, 0.5, 0.5]),
        _solid("wall", "box", [0, 0, 1], [0.04, 4, 2]),
    )
    frames = _frames(4)
    body = Body(
        target="ball",
        velocity=[120, 0, 0],
        gravity=0,
        restitution=0.5,
        obstacles=["wall"],
    )
    apply_physics(scene, frames, [body])
    x = [position[0] for position in _positions(frames)]
    assert x[1] == pytest.approx(-2.405, abs=1e-6)
    assert x[2] - x[1] == pytest.approx(-60 / 24)
    assert all(value <= -0.27 for value in x)


def test_rounded_box_corner_near_miss_does_not_bounce() -> None:
    scene = _scene(
        _solid("ball", "sphere", [-2, 0.9, 0.9], [1, 1, 1]),
        _solid("box", "box", [0, 0, 0], [1, 1, 1]),
    )
    frames = _frames(2)
    apply_physics(
        scene,
        frames,
        [
            Body(
                target="ball",
                velocity=[96, 0, 0],
                gravity=0,
                floor=-2,
                obstacles=["box"],
            )
        ],
    )
    # The center passes through the expanded AABB on both Y and Z but
    # remains farther than radius 0.5 from the actual box edge.
    assert _positions(frames)[1] == pytest.approx([2, 0.9, 0.9])


def test_top_support_and_rolling_off_a_box() -> None:
    box = _solid("platform", "box", [0, 0, 0], [1, 1, 1])
    falling = _scene(_solid("ball", "sphere", [0, 0, 2], [0.5, 0.5, 0.5]), box)
    frames = _frames(48)
    apply_physics(
        falling, frames, [Body(target="ball", restitution=0, obstacles=["platform"])]
    )
    assert _positions(frames)[-1] == [0, 0, 0.75]

    moving = _scene(_solid("ball", "sphere", [0, 0, 0.75], [0.5, 0.5, 0.5]), box)
    frames = _frames(37)
    apply_physics(
        moving,
        frames,
        [
            Body(
                target="ball",
                velocity=[1, 0, 0],
                friction=0,
                restitution=0,
                floor=-2,
                obstacles=["platform"],
            )
        ],
    )
    assert _positions(frames)[8][2] == 0.75
    assert _positions(frames)[-1][2] < 0


def test_ground_friction_spin_and_repeatability() -> None:
    scene = _scene(
        _solid("ball", "sphere", [0, 0, 0.5], [1, 1, 1], rotation=[0, 0, 37])
    )
    frames = _frames(73)
    expected = deepcopy(frames)
    body = Body(target="ball", velocity=[3, 0, 0], friction=0.5)
    apply_physics(scene, frames, [body])
    apply_physics(scene, expected, [body])
    assert frames == expected
    assert _positions(frames)[-1] == _positions(frames)[-2]
    assert frames[0]["transforms"]["ball"]["rotation_deg"] == [0, 0, 37]
    assert frames[10]["transforms"]["ball"]["rotation_deg"][1] > 0
    unspun = _frames(73)
    apply_physics(scene, unspun, [body.model_copy(update={"spin": False})])
    assert _positions(unspun) == _positions(frames)
    assert all(
        frame["transforms"]["ball"]["rotation_deg"] == [0, 0, 37] for frame in unspun
    )


@pytest.mark.parametrize(
    "event",
    [{"kind": "left_hand", "target": "ball"}, {"kind": "right_hand", "target": "wall"}],
)
def test_tracked_or_held_spheres_and_obstacles_are_rejected_atomically(
    event: dict,
) -> None:
    scene = _scene(
        _solid("ball", "sphere", [0, 0, 1], [1, 1, 1]),
        _solid("wall", "box", [5, 0, 2], [1, 1, 1]),
    )
    body = Body(target="ball", obstacles=["wall"])
    frames = _frames(4)
    frames[2]["interactions"] = [event]
    original = deepcopy(frames)
    with pytest.raises(ValueError, match="tracked or hand-held"):
        apply_physics(scene, frames, [body])
    assert frames == original
    frames[2]["interactions"][0]["kind"] = "look"
    frames[1]["transforms"][event["target"]] = {}
    with pytest.raises(ValueError, match="tracked or hand-held"):
        apply_physics(scene, frames, [body])
    frames[1]["transforms"].clear()
    apply_physics(scene, frames, [body])
    assert "ball" in frames[1]["transforms"]


@pytest.mark.parametrize(
    ("objects", "body", "message"),
    [
        (
            [_solid("ball", "cylinder", [0, 0, 2], [1, 1, 1])],
            Body(target="ball"),
            "solid sphere",
        ),
        (
            [_solid("ball", "sphere", [0, 0, 2], [1, 2, 1])],
            Body(target="ball"),
            "uniformly scaled",
        ),
        (
            [_solid("ball", "sphere", [0, 0, 0], [1, 1, 1])],
            Body(target="ball"),
            "starts inside",
        ),
        (
            [
                _solid("ball", "sphere", [0, 0, 1], [1, 1, 1]),
                _solid("wall", "box", [0.9, 0, 1], [1, 1, 1]),
            ],
            Body(target="ball", obstacles=["wall"]),
            "starts inside",
        ),
        (
            [
                _solid("ball", "sphere", [0, 0, 1], [1, 1, 1]),
                _solid("wall", "box", [5, 0, 2], [1, 1, 1], rotation=[0, 0, 45]),
            ],
            Body(target="ball", obstacles=["wall"]),
            "axis-aligned",
        ),
    ],
)
def test_rejects_invalid_physics_geometry(
    objects: list[dict], body: Body, message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        apply_physics(_scene(*objects), _frames(2), [body])


def test_rejects_invalid_constraints() -> None:
    scene = _scene(_solid("ball", "sphere", [0, 0, 2], [1, 1, 1]))
    with pytest.raises(ValueError, match="one physics body"):
        apply_physics(scene, _frames(2), [Body(target="ball"), Body(target="ball")])
    with pytest.raises(ValueError, match="unique static objects"):
        apply_physics(scene, _frames(2), [Body(target="ball", obstacles=["ball"])])
    with pytest.raises(ValueError, match="480"):
        apply_physics(scene, _frames(481), [Body(target="ball")])
    for field in ({"restitution": 2}, {"friction": -1}, {"gravity": -1}):
        with pytest.raises(ValidationError):
            Body.model_validate({"target": "ball", **field})

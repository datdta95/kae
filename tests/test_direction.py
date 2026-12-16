import pytest
from pydantic import ValidationError

from kae.animation.direction import Direction, compile_direction


def action(kind, actor, start, end, **fields):
    return dict(kind=kind, actor=actor, start=start, end=end) | fields


def scene(*actions, **changes):
    return (
        dict(
            schema_version=1,
            duration_frames=48,
            actors={"left": -2, "right": 2, "third": 4},
            props={"star": [-1, 0.2], "ball": [3, 0]},
            actions=list(actions),
        )
        | changes
    )


def compile_scene(*actions, **changes):
    return compile_direction(Direction.model_validate(scene(*actions, **changes)))


def transfer(start=14, end=22):
    return (
        action("give", "left", start, end, prop="star", partner="right"),
        action("receive", "right", start, end, prop="star", partner="left"),
    )


def test_locomotion_is_absolute_and_jump_follows_a_parabola():
    frames = compile_scene(
        action("walk", "left", 3, 19, x=1),
        action("run", "right", 3, 19, x=-1),
        action("jump", "left", 23, 31, height=0.8),
    )["actors"]
    left, right = frames["left"], frames["right"]
    assert left[0]["x"] == left[2]["x"] == -2
    assert left[6]["x"] == pytest.approx(-1.53125)
    assert left[18]["x"] == left[-1]["x"] == 1
    assert right[18]["x"] == right[-1]["x"] == -1
    assert left[2]["z"] == left[18]["z"] == right[18]["z"] == 0
    assert max(p["z"] for p in right[:19]) > max(p["z"] for p in left[:19])
    assert left[22]["z"] == left[30]["z"] == 0
    assert left[24]["z"] == left[28]["z"] == pytest.approx(0.6)
    assert left[26]["z"] == pytest.approx(0.8)
    assert left[26]["wing"] > 0
    assert len(left) == 48


def test_gaze_tracks_moving_actor_and_prop_independently_of_locomotion():
    result = compile_scene(
        action("run", "left", 1, 24, x=3),
        action("look_at", "left", 1, 24, target="right"),
        action("look_at", "third", 1, 12, target="star"),
        action("pick_up", "left", 1, 10, prop="star"),
    )
    left = result["actors"]["left"]
    third = result["actors"]["third"]
    assert left[0]["look_x"] == 1
    assert left[23]["look_x"] == -1
    assert left[24]["look_x"] == 0
    assert third[0]["look_z"] < 0
    assert third[9]["look_z"] > third[0]["look_z"]
    assert max(abs(p[axis]) for p in third for axis in ("look_x", "look_z")) <= 1


def test_pickup_give_and_receive_move_prop_between_hands_and_follow_new_owner():
    steps = (
        action("pick_up", "left", 3, 7, prop="star"),
        *transfer(),
        action("run", "right", 15, 35, x=3),
        action("jump", "right", 36, 44, height=0.4),
        action("pick_up", "third", 3, 8, prop="ball"),
    )
    result = compile_scene(*reversed(steps))
    assert result == compile_scene(*steps)
    star = result["props"]["star"]
    ball = result["props"]["ball"]
    right = result["actors"]["right"]
    assert star[:3] == [[-1, 0.2]] * 3
    assert -1.35 < star[4][0] < -1
    assert star[6] == star[13] == pytest.approx([-1.35, 1])
    assert -1.35 < star[17][0] < right[17]["x"] - 0.65
    assert star[21] == pytest.approx([right[21]["x"] - 0.65, right[21]["z"] + 1])
    assert star[39] == pytest.approx([2.35, 1.4])
    assert star[-1] == pytest.approx([2.35, 1])
    assert ball[0] == [3, 0]
    assert ball[-1] == pytest.approx([3.35, 1])


def test_single_frame_pickup_and_repeated_handoffs():
    result = compile_scene(
        action("pick_up", "left", 1, 1, prop="star"),
        *transfer(2, 4),
        action("give", "right", 5, 7, prop="star", partner="third"),
        action("receive", "third", 5, 7, prop="star", partner="right"),
    )
    star = result["props"]["star"]
    assert star[0] == star[1] == pytest.approx([-1.35, 1])
    assert star[3] == star[4] == pytest.approx([1.35, 1])
    assert star[6] == star[-1] == pytest.approx([3.35, 1])


@pytest.mark.parametrize(
    "data, expected",
    [
        (scene(schema_version=True), "valid integer"),
        (scene(duration_frames=481), "less than or equal"),
        (scene(actors={"left": float("inf")}), "finite number"),
        (scene(actors={"left": 0, " left ": 0}), "distinct after trimming"),
        (scene(props={"star": [0]}), "at least 2"),
        (scene(props={"left": [0, 1]}), "names must be distinct"),
        (scene(actions=[{"kind": "skip"}]), "does not match"),
        (scene(action("walk", "left", 1, 4, x="2")), "valid number"),
        (scene(action("walk", "left", 1, 4, x=2, speed=5)), "Extra inputs"),
        (scene(action("walk", "left", 5, 1, x=2)), "start <= end"),
        (scene(action("jump", "left", 1, 49, height=2)), "duration_frames"),
        (scene(action("jump", "left", 1, 3, height=float("nan"))), "finite number"),
        (
            scene(
                action("walk", "left", 1, 5, x=2),
                action("jump", "left", 5, 7, height=1),
            ),
            "Overlapping motion",
        ),
        (scene(action("look_at", "absent", 1, 3, target="left")), "Unknown actor"),
        (
            scene(action("look_at", "left", 1, 3, target="absent")),
            "Invalid look target",
        ),
        (scene(action("look_at", "left", 1, 3, target="left")), "Invalid look target"),
        (scene(action("pick_up", "left", 1, 3, prop="absent")), "Unknown prop"),
        (
            scene(
                action("pick_up", "left", 1, 10, prop="star"),
                action("pick_up", "right", 10, 12, prop="star"),
            ),
            "Overlapping actions on prop",
        ),
        (
            scene(
                action("pick_up", "left", 1, 3, prop="star"),
                action("pick_up", "left", 4, 7, prop="ball"),
            ),
            "hands occupied",
        ),
        (scene(*transfer()), "does not own"),
        (
            scene(action("pick_up", "left", 1, 3, prop="star"), transfer()[0]),
            "matching reciprocal",
        ),
        (
            scene(
                action("pick_up", "left", 1, 3, prop="star"),
                transfer()[0],
                transfer(14, 23)[1],
            ),
            "matching reciprocal",
        ),
        (
            scene(
                action("pick_up", "left", 1, 3, prop="star"),
                action("pick_up", "right", 1, 3, prop="ball"),
                *transfer(),
            ),
            "already holds",
        ),
    ],
)
def test_direction_rejects_bad_data_during_validation(data, expected):
    with pytest.raises(ValidationError, match=expected):
        Direction.model_validate(data)

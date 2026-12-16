import pytest
from pydantic import ValidationError

from kae.animation.pose import PoseTrack


@pytest.fixture
def track() -> PoseTrack:
    return PoseTrack.model_validate(
        {
            "object_id": "host",
            "keys": [
                {"frame": 2, "joints": {"left_arm": [0, 90, 0]}, "smile": 1},
                {"frame": 10, "joints": {"left_forearm": [-80, 0, 40]}, "blink": 1},
            ],
        }
    )


def test_holds_end_poses_and_defaults_omitted_channels(track: PoseTrack) -> None:
    left = track.sample(1)
    right = track.sample(99)
    assert left == track.sample(2)
    assert right == track.sample(10)
    assert left["joints"]["left_arm"] == [0, 90, 0]
    assert left["joints"]["left_forearm"] == [0, 0, 0]
    assert right["joints"]["left_arm"] == [0, 0, 0]
    assert right["joints"]["left_forearm"] == [-80, 0, 40]
    assert right["joints"]["head"] == right["joints"]["torso"] == [0, 0, 0]
    assert (left["blink"], left["smile"], right["blink"], right["smile"]) == (
        0,
        1,
        1,
        0,
    )


def test_uses_smoothstep_for_joint_angles_and_expressions(track: PoseTrack) -> None:
    pose = track.sample(4)
    assert pose["joints"]["left_arm"] == [0, 90 * 0.84375, 0]
    assert pose["joints"]["left_forearm"] == [-80 * 0.15625, 0, 40 * 0.15625]
    assert (pose["blink"], pose["smile"]) == (0.15625, 0.84375)
    assert pose == PoseTrack.model_validate_json(track.model_dump_json()).sample(4)


def test_sample_is_independent_of_mutations_to_returned_values(
    track: PoseTrack,
) -> None:
    frame = track.sample(2)
    frame["joints"]["left_arm"][0] = 10
    frame["joints"]["head"][0] = 20
    assert track.keys[0].joints["left_arm"] == [0, 90, 0]
    assert track.sample(2)["joints"]["head"] == [0, 0, 0]
    assert track.sample(2)["joints"]["left_arm"] == [0, 90, 0]


@pytest.mark.parametrize("frame", [0, -1, 1.0, True])
def test_sample_requires_a_positive_integer(track: PoseTrack, frame: int) -> None:
    with pytest.raises(ValueError, match="positive integer"):
        track.sample(frame)


@pytest.mark.parametrize(
    "key",
    [
        {"frame": 0, "joints": {}},
        {"frame": 1.0, "joints": {}},
        {"frame": True, "joints": {}},
        {"frame": 1, "joints": {"fingers": [0, 0, 0]}},
        {"frame": 1, "joints": {"head": [0, 0]}},
        {"frame": 1, "joints": {"head": [0, 0, 0, 0]}},
        {"frame": 1, "joints": {"head": [181, 0, 0]}},
        {"frame": 1, "joints": {"head": [0, 0, -181]}},
        {"frame": 1, "joints": {"head": [0, "90", 0]}},
        {"frame": 1, "joints": {"head": [0, float("nan"), 0]}},
        {"frame": 1, "joints": {}, "blink": 1.1},
        {"frame": 1, "joints": {}, "smile": -0.1},
        {"frame": 1, "joints": {}, "smile": True},
        {"frame": 1, "joints": {}, "unexpected": True},
    ],
)
def test_rejects_invalid_keys(key: dict) -> None:
    with pytest.raises(ValidationError):
        PoseTrack.model_validate({"object_id": "host", "keys": [key]})


def test_one_key_is_valid_and_held_indefinitely() -> None:
    track = PoseTrack.model_validate(
        {
            "object_id": "host",
            "keys": [{"frame": 1, "joints": {"left_shin": [180, -180, 0]}}],
        }
    )
    assert track.sample(1) == track.sample(999)
    assert track.sample(1)["joints"]["left_shin"] == [180, -180, 0]


@pytest.mark.parametrize("frames", [[], [3, 3], [10, 3]])
def test_keys_must_be_nonempty_and_strictly_increasing(frames: list[int]) -> None:
    with pytest.raises(ValidationError):
        PoseTrack.model_validate(
            {
                "object_id": "host",
                "keys": [{"frame": frame, "joints": {}} for frame in frames],
            }
        )

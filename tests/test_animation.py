import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from kae.animation import Animation
from kae.scene import Scene

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


@pytest.fixture
def motion() -> dict:
    return json.loads((EXAMPLES / "motion.json").read_text(encoding="utf-8"))


@pytest.fixture
def scene() -> Scene:
    return Scene.model_validate_json(
        (EXAMPLES / "hosted.json").read_text(encoding="utf-8")
    )


def test_demo_motion_loops_with_landing_and_state_changes(
    motion: dict, scene: Scene
) -> None:
    clip = Animation.model_validate(motion)
    clip.validate_scene(scene)
    assert (clip.fps, clip.duration_frames) == (24, 120)
    assert clip.sample(1) == clip.sample(120)
    assert clip.sample(1) == {
        obj.id: obj.transform for obj in scene.objects if obj.id in {"host", "ball"}
    }
    assert clip.states(1) == clip.states(120) == {"host": "idle"}
    assert clip.states(7) == {"host": "idle"}
    assert clip.states(8) == {"host": "greeting"}
    assert clip.states(65) == {"host": "settling"}
    assert clip.sample(23)["host"].position[2] > 0
    assert clip.sample(19)["ball"].position[2] > clip.sample(31)["ball"].position[2]

    drum = next(obj for obj in scene.objects if obj.id == "drum")
    drum_top = drum.transform.position[2] + drum.transform.scale[2] / 2
    assert drum_top == pytest.approx(0.5)
    for frame in range(1, clip.duration_frames + 1):
        ball = clip.sample(frame)["ball"]
        assert ball.position[2] - ball.scale[2] / 2 >= drum_top - 1e-12
    landing = clip.sample(31)["ball"]
    assert landing.position[2] - landing.scale[2] / 2 == pytest.approx(drum_top)


@pytest.mark.parametrize(
    ("curve", "weight"),
    [
        ({"interpolation": "linear"}, 0.25),
        ({"interpolation": "ease"}, 0.15625),
        ({"interpolation": "bezier", "bezier": [0, 0.5]}, 0.0859375),
    ],
)
def test_transform_sampling_is_absolute_and_deterministic(
    curve: dict, weight: float
) -> None:
    clip = Animation.model_validate(
        {
            "schema_version": 2,
            "id": "spin",
            "name": "Spin",
            "scene_id": "scene",
            "duration_frames": 12,
            "tracks": [
                {
                    "object_id": "part",
                    "keyframes": [
                        {"frame": 3, "transform": {}, **curve},
                        {
                            "frame": 11,
                            "transform": {
                                "position": [4, 2, -3],
                                "rotation_deg": [0, 90, 360],
                                "scale": [1, 2, 0.5],
                            },
                        },
                    ],
                }
            ],
        }
    )
    sample = clip.sample(5)["part"]
    assert sample.position == pytest.approx([4 * weight, 2 * weight, -3 * weight])
    assert sample.rotation_deg == pytest.approx([0, 90 * weight, 360 * weight])
    assert sample.scale == pytest.approx([1, 1 + weight, 1 - 0.5 * weight])
    assert clip.sample(1) == clip.sample(3)
    assert clip.sample(11) == clip.sample(12)
    assert clip.sample(11)["part"].rotation_deg[2] == 360
    clip.sample(3)["part"].position[0] = 99
    assert clip.sample(3)["part"].position[0] == 0


@pytest.mark.parametrize("frame", [0, -1, True, 2.0, 121])
def test_invalid_frame_is_rejected_by_both_sampling_methods(
    motion: dict, frame: int
) -> None:
    clip = Animation.model_validate(motion)
    with pytest.raises(ValueError, match="integer from 1 to 120"):
        clip.sample(frame)
    with pytest.raises(ValueError, match="integer from 1 to 120"):
        clip.states(frame)


@pytest.mark.parametrize(
    ("path", "value", "message"),
    [
        (("duration_frames",), 8, "exceeds duration"),
        (("tracks", 1, "object_id"), "host", "one transform track"),
        (("tracks", 0, "keyframes", 1, "frame"), 1, "strictly increasing"),
        (
            ("tracks", 0, "keyframes", 0, "interpolation"),
            "bezier",
            "requires two ordered",
        ),
        (("tracks", 0, "keyframes", 2, "bezier"), [0.8, 0.2], "requires two ordered"),
        (("state_machines", 0, "states"), ["idle", "idle"], "must be unique"),
        (("state_machines", 0, "initial_state"), "unknown", "Unknown initial"),
        (("state_machines", 0, "transitions", 1, "frame"), 8, "strictly increasing"),
        (
            ("state_machines", 0, "transitions", 1, "from_state"),
            "idle",
            "must transition from",
        ),
        (
            ("state_machines", 0, "transitions", 2, "to_state"),
            "unknown",
            "Unknown destination",
        ),
        (("state_machines", 0, "transitions", 2, "frame"), 121, "exceeds duration"),
    ],
)
def test_invalid_clip_is_rejected(
    motion: dict, path: tuple[str | int, ...], value: object, message: str
) -> None:
    node = motion
    for key in path[:-1]:
        node = node[key]
    node[path[-1]] = value
    with pytest.raises(ValidationError, match=message):
        Animation.model_validate(motion)


@pytest.mark.parametrize("wrong_binding", ["scene", "track", "solid", "missing_actor"])
def test_scene_binding_is_validated(
    motion: dict, scene: Scene, wrong_binding: str
) -> None:
    if wrong_binding == "scene":
        motion["scene_id"] = "elsewhere"
    elif wrong_binding == "track":
        motion["tracks"][0]["object_id"] = "other"
    elif wrong_binding == "solid":
        motion["state_machines"][0]["object_id"] = "ball"
    else:
        motion["state_machines"][0]["object_id"] = "missing"
    with pytest.raises(ValueError):
        Animation.model_validate(motion).validate_scene(scene)

from copy import deepcopy

from kae.animation import Animation, Keyframe, Track
from kae.scene.geometry import Transform
from kae.story import Story
from kae.story.review import _studio_issues, motion_issues


def _part(name: str, groups: list[str], z: float, scale: float) -> dict:
    return dict(
        id=name,
        kind="solid",
        primitive="sphere",
        material_id="paint",
        groups=groups,
        transform=dict(position=[0, 0, z], scale=[scale] * 3),
    )


def _story(studio: bool = True) -> dict:
    return dict(
        id="qa",
        schema_version=1,
        materials=[dict(id="paint", color=[1, 1, 1])],
        assets={
            "player": dict(
                parts=[
                    _part("head", ["head"], 1.7, 0.8),
                    _part("eye", ["eye"], 1.5, 0.1),
                ]
            )
        },
        shots=[
            dict(
                id="take",
                studio=studio,
                frames=2,
                objects={"player": dict(asset="player")},
                movie=dict(
                    camera=dict(position=[0, -4, 1.5], target=[0, 0, 1.5], lens_mm=72),
                    background=[0, 0, 0],
                ),
            )
        ],
    )


def test_edges_opt_in_and_frame_grouping() -> None:
    data = _story()
    data["shots"][0]["objects"]["exit"] = dict(asset="player", position=[5, 0, 0])
    story = Story.model_validate(data)
    assert motion_issues(story, story.shots[0]) == [
        dict(code="actor_out_of_frame", actors=["exit"], start_frame=1, end_frame=2),
        dict(code="head_cropped", actors=["player"], start_frame=1, end_frame=2),
    ]
    data["shots"][0]["studio"] = False
    story = Story.model_validate(data)
    assert motion_issues(story, story.shots[0]) == []


def test_next_camera_key_recovers_the_head() -> None:
    data = _story()
    movie = data["shots"][0]["movie"]
    movie["camera_keys"] = [dict(deepcopy(movie["camera"]), frame=2, lens_mm=42)]
    story = Story.model_validate(data)
    assert motion_issues(story, story.shots[0]) == [
        dict(code="head_cropped", actors=["player"], start_frame=1, end_frame=1),
    ]


def test_dynamic_proxy_penetration_uses_baked_displacement() -> None:
    data = _story()
    data["assets"]["sphere"] = dict(parts=[_part("solid", [], 0.25, 1)])
    shot = data["shots"][0]
    shot["objects"] = {
        "a": dict(asset="sphere", position=[-0.5, 0, 0.5]),
        "b": dict(asset="sphere", position=[0.5, 0, 0.5]),
    }
    shot["physics"] = dict(
        gravity=0, bodies=[dict(actor=name, radius=0.5) for name in ("a", "b")]
    )
    story = Story.model_validate(data)
    rest = {
        "a.solid": Transform(position=[-0.5, 0, 0.75]),
        "b.solid": Transform(position=[0.5, 0, 0.75]),
    }
    clip = Animation(
        schema_version=2,
        id="take",
        name="take",
        scene_id="take",
        duration_frames=2,
        tracks=[
            Track(
                object_id="b.solid",
                keyframes=[
                    Keyframe(frame=1, transform=rest["b.solid"]),
                    Keyframe(frame=2, transform=Transform(position=[0.25, 0, 0.75])),
                ],
            )
        ],
    )
    assert _studio_issues(story, story.shots[0], rest, clip) == [
        dict(
            code="body_penetration",
            actors=["a", "b"],
            start_frame=2,
            end_frame=2,
            metres=0.25,
        )
    ]

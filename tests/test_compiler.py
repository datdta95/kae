import pytest
from pydantic import ValidationError

from kae.animation import Animation
from kae.library import compiler
from kae.library.compiler import Action, Expression, Performance, compile_animation
from kae.scene import Scene


@pytest.fixture
def scene() -> Scene:
    return Scene.model_validate(
        {
            "schema_version": 2,
            "id": "clock",
            "name": "Clock",
            "materials": [{"id": "oak", "color": [0.4, 0.2, 0.1]}],
            "objects": [
                {"kind": "character", "id": "ada", "character_id": "ada-dna"},
                {"kind": "character", "id": "linh", "character_id": "linh-dna"},
                {
                    "kind": "solid",
                    "id": "clock",
                    "primitive": "box",
                    "material_id": "oak",
                },
            ],
        }
    )


@pytest.fixture
def action() -> Action:
    return Action.model_validate(
        {
            "schema_version": 1,
            "id": "wave",
            "name": "Wave",
            "duration_frames": 5,
            "keys": [
                {"frame": 1, "joints": {"left_arm": [0, 45, 0]}},
                {"frame": 5, "joints": {"left_arm": [0, 0, 90]}},
            ],
        }
    )


@pytest.fixture
def expression() -> Expression:
    return Expression.model_validate(
        {
            "schema_version": 1,
            "id": "smile",
            "name": "Smile",
            "duration_frames": 3,
            "keys": [
                {"frame": 1, "blink": 1},
                {"frame": 3, "smile": 0.8},
            ],
        }
    )


@pytest.fixture
def performance() -> Performance:
    return Performance.model_validate(
        {
            "schema_version": 1,
            "id": "greeting",
            "name": "Greeting",
            "scene_id": "clock",
            "duration_frames": 12,
            "bindings": [
                {
                    "object_id": "ada",
                    "action": "wave",
                    "expression": "smile",
                    "duration_frames": 4,
                },
                {
                    "object_id": "linh",
                    "action": "wave",
                    "expression": "smile",
                    "start_frame": 3,
                    "duration_frames": 8,
                },
            ],
        }
    )


def test_compiles_reusable_clips_with_independent_actor_timing(
    performance: Performance, scene: Scene, action: Action, expression: Expression
) -> None:
    actions, expressions = {"wave": action}, {"smile": expression}
    animation = compile_animation(performance, scene, actions, expressions)
    assert (animation.schema_version, animation.id, animation.scene_id) == (
        2,
        "greeting",
        "clock",
    )
    assert (animation.fps, animation.duration_frames) == (24, 12)
    assert (
        animation.model_dump_json()
        == compile_animation(performance, scene, actions, expressions).model_dump_json()
    )
    assert Animation.model_validate_json(animation.model_dump_json()) == animation

    ada, linh = animation.poses
    neutral = linh.sample(2)
    assert all(angles == [0, 0, 0] for angles in neutral["joints"].values())
    assert neutral["blink"] == neutral["smile"] == 0
    assert linh.sample(3) == ada.sample(1)
    assert linh.sample(4) == ada.sample(2)
    assert ada.sample(2)["joints"]["left_arm"] == pytest.approx([0, 37.96875, 14.0625])
    assert ada.sample(2)["blink"] == 0.5
    assert ada.sample(2)["smile"] == 0.4
    assert ada.sample(4)["joints"]["left_arm"] != linh.sample(7)["joints"]["left_arm"]
    assert ada.sample(5) == neutral
    assert linh.sample(7) == linh.sample(10)
    assert linh.sample(10)["joints"]["left_arm"] == [0, 0, 90]
    assert linh.sample(10)["smile"] == 0.8
    assert linh.sample(11) == linh.sample(12) == neutral


def test_one_frame_binding_has_an_exact_neutral_boundary(
    performance: Performance, scene: Scene, action: Action, expression: Expression
) -> None:
    document = performance.model_dump()
    document["bindings"] = [
        document["bindings"][0] | {"start_frame": 12, "duration_frames": 1}
    ]
    (compiled,) = compile_animation(
        Performance.model_validate(document),
        scene,
        {"wave": action},
        {"smile": expression},
    ).poses
    assert [key.frame for key in compiled.keys] == [11, 12]
    assert compiled.sample(11)["blink"] == 0
    assert compiled.sample(12)["blink"] == 1


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("scene_id", "elsewhere"),
        ("object_id", "clock"),
        ("object_id", "absent"),
        ("action", "unknown"),
        ("expression", "unknown"),
    ],
)
def test_compile_rejects_bad_references(
    performance: Performance,
    scene: Scene,
    action: Action,
    expression: Expression,
    key: str,
    value: str,
) -> None:
    document = performance.model_dump()
    if key == "scene_id":
        document[key] = value
    else:
        document["bindings"][0][key] = value
    with pytest.raises(ValueError, match=value):
        compile_animation(
            Performance.model_validate(document),
            scene,
            {"wave": action},
            {"smile": expression},
        )


def test_rejects_library_id_alias(
    performance: Performance, scene: Scene, action: Action, expression: Expression
) -> None:
    invalid_library = {"wave": action.model_copy(update={"id": "other"})}
    with pytest.raises(ValueError, match="Invalid action 'wave'"):
        compile_animation(performance, scene, invalid_library, {"smile": expression})


def test_invalid_clip_documents_are_rejected(
    action: Action, expression: Expression
) -> None:
    body = action.model_dump()
    face = expression.model_dump()
    invalid = [
        (Action, body | {"schema_version": True}),
        (Action, body | {"duration_frames": 3}),
        (Action, body | {"keys": list(reversed(body["keys"]))}),
        (Action, body | {"keys": [body["keys"][0] | {"smile": 1}]}),
        (Action, body | {"keys": [{"frame": 1, "joints": {"head": [181, 0, 0]}}]}),
        (Expression, face | {"keys": [face["keys"][0] | {"joints": {}}]}),
        (Expression, face | {"keys": [{"frame": 1, "blink": 1.1}]}),
    ]
    for model, document in invalid:
        with pytest.raises(ValidationError):
            model.model_validate(document)


def test_rejects_overlapping_bindings_on_same_actor_and_out_of_bounds(
    performance: Performance,
) -> None:
    plan = performance.model_dump()
    with pytest.raises(ValidationError, match="one performance binding"):
        Performance.model_validate(plan | {"bindings": [plan["bindings"][0]] * 2})
    with pytest.raises(ValidationError, match="exceeds duration_frames"):
        Performance.model_validate(plan | {"duration_frames": 9})


def test_rejects_performance_without_actor_bindings(performance: Performance) -> None:
    with pytest.raises(ValidationError, match="at least 1"):
        Performance.model_validate(performance.model_dump() | {"bindings": []})


def test_aggregate_budget_includes_guards_and_held_tail(
    performance: Performance,
    scene: Scene,
    action: Action,
    expression: Expression,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(compiler, "MAX_BAKED_POSE_KEYS", 13)
    animation = compile_animation(
        performance, scene, {"wave": action}, {"smile": expression}
    )
    assert [len(track.keys) for track in animation.poses] == [5, 8]

    def unexpected_bake(*args: object) -> None:
        pytest.fail("Budget must be checked before any actor is baked")

    monkeypatch.setattr(compiler, "_bake", unexpected_bake)
    monkeypatch.setattr(compiler, "MAX_BAKED_POSE_KEYS", 12)
    with pytest.raises(ValueError, match="limit of 12 baked pose keys"):
        compile_animation(performance, scene, {"wave": action}, {"smile": expression})


def test_large_held_tail_uses_one_key(
    performance: Performance,
    scene: Scene,
    action: Action,
    expression: Expression,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    duration = 10**10
    document = performance.model_dump()
    document["duration_frames"] = duration
    document["bindings"] = [
        document["bindings"][0] | {"start_frame": 2, "duration_frames": duration - 2}
    ]
    monkeypatch.setattr(compiler, "MAX_BAKED_POSE_KEYS", 8)
    (track,) = compile_animation(
        Performance.model_validate(document),
        scene,
        {"wave": action},
        {"smile": expression},
    ).poses
    assert [key.frame for key in track.keys] == [
        1,
        2,
        3,
        4,
        5,
        6,
        duration - 1,
        duration,
    ]
    assert track.sample(6) == track.sample(duration - 1)
    assert track.sample(duration)["blink"] == track.sample(duration)["smile"] == 0

"""Rig data and authored motion are tested without the Blender dependency."""

from pathlib import Path
from typing import get_args
import json

import pytest
from pydantic import ValidationError

from kae.animation import Animation
from kae.animation.pose import Joint
from kae.character import Character
from kae.render import Preview, packet, sample
from kae.render.rig import rig
from kae.scene import Scene


def read(name):
    return json.loads(
        (Path(__file__).resolve().parents[1] / "examples" / f"{name}.json").read_text(
            encoding="utf-8"
        )
    )


def test_skeleton_and_bindings():
    actor = Character.model_validate(read("wave-actor"))
    bones, parts = rig(actor)
    assert set(bones) == set(get_args(Joint))
    for side in ("left", "right"):
        for lower, upper in (("forearm", "arm"), ("shin", "leg")):
            name = f"{side}_{lower}"
            parent = f"{side}_{upper}"
            assert bones[name]["parent"] == parent
            assert bones[name]["start"] == bones[parent]["end"]
        assert bones[f"{side}_arm"]["parent"] == "torso"
        assert bones[f"{side}_leg"]["parent"] is None
    assert bones["head"]["parent"] == "torso"
    assert all(p["bone"] in bones for p in parts)
    lookup = {p["id"]: p for p in parts}
    assert lookup["shoe1"]["bone"] == "right_shin"
    assert lookup["hand-1"]["bone"] == "left_forearm"
    assert lookup["hair"]["bone"] == "head"
    assert lookup["spark1"]["blink_origin"] == lookup["right_eye"]["position"][2]
    assert lookup["mouth"]["smile"]


def test_pose_packet_preserves_loop_and_gestures():
    actor = Character.model_validate(read("wave-actor"))
    motion = Animation.model_validate(read("wave"))
    data = packet(
        Scene.model_validate(read("wave-stage")),
        {actor.id: actor},
        motion,
        Preview.model_validate(read("wave-camera")),
        0,
    )
    frames = data["frames"]
    assert len(frames) == 120
    assert frames[0] | {"number": 120} == frames[-1]
    assert frames[8]["poses"]["host"]["blink"] == 1
    assert frames[32]["poses"]["host"]["smile"] == 1
    joints = frames[67]["poses"]["host"]["joints"]
    assert joints["left_leg"] != joints["right_leg"]
    assert frames[32] == sample(motion, 33)
    assert (
        frames[32]["poses"]["host"]["joints"]["right_forearm"]
        != frames[39]["poses"]["host"]["joints"]["right_forearm"]
    )
    assert all(
        f["transforms"]["ball"]["position"][2] - f["transforms"]["ball"]["scale"][2] / 2
        >= 0.5 - 1e-10
        for f in frames
    )


def test_legacy_packets_remain_static():
    actor = Character.model_validate(read("performer"))
    motion = Animation.model_validate(read("motion"))
    data = packet(
        Scene.model_validate(read("stage")),
        {actor.id: actor},
        motion,
        Preview.model_validate(read("preview")),
        0,
        frame=19,
    )
    assert not any(obj["bones"] for obj in data["objects"])
    assert data["frames"][0]["poses"] == {}
    assert not any(
        "attachment" in a for a in actor.model_dump(exclude_none=True)["accessories"]
    )


@pytest.mark.parametrize("target", ["missing", "ball"])
def test_reject_non_actor(target):
    motion = read("wave")
    motion["poses"][0]["object_id"] = target
    with pytest.raises(ValueError, match="character object"):
        Animation.model_validate(motion).validate_scene(
            Scene.model_validate(read("wave-stage"))
        )


def test_invalid_keys_and_duplicate_poses():
    motion = read("wave")
    motion["poses"] *= 2
    with pytest.raises(ValidationError, match="one pose"):
        Animation.model_validate(motion)
    motion["poses"].pop()
    motion["poses"][0]["keys"][-1]["frame"] = 121
    with pytest.raises(ValidationError, match="exceeds duration"):
        Animation.model_validate(motion)


def test_attachment_validation_and_signature():
    data = read("wave-actor")
    character = Character.model_validate(data)
    data["accessories"][0]["attachment"] = "left_forearm"
    assert (
        character.identity_signature()
        != Character.model_validate(data).identity_signature()
    )
    data["accessories"][0]["attachment"] = "finger"
    with pytest.raises(ValidationError):
        Character.model_validate(data)


def test_tiny_segment_rejected_before_blender():
    data = read("wave-actor")
    data["proportions"]["arm_length"] = 1e-10
    with pytest.raises(ValueError, match="left_arm"):
        rig(Character.model_validate(data))


def test_generated_names_do_not_collide_with_accessories():
    data = read("wave-actor")
    data["accessories"][0]["id"] = "right_forearm"
    _, parts = rig(Character.model_validate(data))
    assert len({p["id"] for p in parts}) == len(parts)
    assert next(p for p in parts if p["id"] == "right_forearm")["bone"] == "head"

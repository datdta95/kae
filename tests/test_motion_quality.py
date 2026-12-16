"""Source-time easing, bounded expressions, speech and mechanical constraints."""

from math import hypot
from pathlib import Path
import runpy

import pytest

from kae.animation import Animation, Track, smootherstep
from kae.animation.pose import PoseTrack
from kae.render import Directed
from kae.render.timeline import Speech, lips
from kae.scene import Scene


def test_quintic_motion_matches_camera_and_transform():
    camera = Directed(
        camera=dict(position=[0, -4, 1], target=[0, 0, 0], lens_mm=40),
        camera_keys=[
            dict(
                frame=11,
                position=[1, -4, 1],
                target=[1, 0, 0],
                lens_mm=60,
                transition="smoother",
            )
        ],
    )
    track = Track(
        object_id="p",
        keyframes=[
            dict(frame=1, transform={}, interpolation="smoother"),
            dict(frame=11, transform=dict(position=[1, 0, 0])),
        ],
    )
    values = [track._sample(i).position[0] for i in range(1, 12)]
    assert [values[0], values[5], values[-1]] == [0, 0.5, 1]
    assert values == sorted(values)
    for i, x in enumerate(values, 1):
        view = camera.camera_at(i, 11)["camera"]
        assert view["position"][0] == view["target"][0] == x
        assert view["lens_mm"] == pytest.approx(40 + 20 * x)
    assert camera.camera_at(3.5, 11)["camera"]["position"][0] == smootherstep(0.25)
    assert 0 < smootherstep(0.001) < 1e-8
    assert smootherstep(0.999) == pytest.approx(1 - smootherstep(0.001))


def test_face_continuity_and_extrema():
    track = PoseTrack(
        object_id="host",
        face_curve="continuous",
        keys=[
            dict(frame=f, joints={}, smile=x, blink=1 - x)
            for f, x in [(1, 0), (11, 0.4), (26, 1), (33, 0.2)]
        ],
    )
    poses = [track.sample(i) for i in range(1, 36)]
    assert poses[9]["smile"] < 0.37 and poses[11]["smile"] > 0.43
    assert poses[25]["smile"] == 1 and poses[-1]["smile"] == 0.2
    for pose in poses:
        assert 0 <= pose["smile"] <= 1
        assert pose["smile"] + pose["blink"] == pytest.approx(1)


def test_smoothing_respects_window_phone_closure_and_manual_key():
    speech = Speech(
        actor="ada",
        start_frame=2,
        end_frame=5,
        language="vi",
        text="a",
        smooth_levels=True,
        phonemes=[dict(ms=84, phone="m")],
        keys=[dict(frame=5, shape="wide")],
    )
    poses = [{} for _ in range(6)]
    lips([{"poses": {"ada": p}} for p in poses], speech, [1, 0, 1, 0, 0, 1], 2)
    assert not poses[0] and not poses[-1]
    assert [p["mouth_open"] for p in poses[1:-1]] == [0.25, 0.5, 0, 0.42]
    assert poses[4]["smile"] == 1


def test_silent_yoke_pin_stays_inside_slider(monkeypatch):
    folder = Path(__file__).resolve().parents[1] / "examples"
    monkeypatch.syspath_prepend(str(folder))
    make = runpy.run_path(str(folder / "showcase.py"))["mechanism"]
    scene, animation, episode = make()
    scene = Scene.model_validate(scene)
    clip = Animation.model_validate(animation)
    clip.validate_scene(scene)
    assert not clip.poses and not episode["timeline"].get("audio")
    assert all(obj.kind == "solid" for obj in scene.objects)
    positions = []
    for n in range(1, clip.duration_frames + 1):
        state = clip.sample(n)
        x, y, _ = state["pin"].position
        assert hypot(x, y) == pytest.approx(0.7)
        assert state["side1"].position[0] - x == pytest.approx(0.205)
        assert x - state["side-1"].position[0] == pytest.approx(0.205)
        assert abs(y) + 0.125 <= 0.85
        positions.append(x)
    assert max(positions) - min(positions) == pytest.approx(1.4)

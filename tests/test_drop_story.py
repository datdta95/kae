"""Check the three scene boundaries and their independent voice envelopes."""

import importlib
from pathlib import Path

import pytest


@pytest.fixture
def story(monkeypatch):
    examples = Path(__file__).resolve().parents[1] / "examples"
    monkeypatch.syspath_prepend(str(examples))
    monkeypatch.chdir(examples / "drop")
    return importlib.import_module("drop_story")


def test_three_shots_have_independent_sets(story):
    shots = [story.shot(i) for i in range(3)]
    assert len({s["id"] for s, _, _ in shots}) == 3
    assert sum(spec["count"] for _, _, spec in shots) == 192
    for scene, clip, spec in shots:
        assert scene["id"] == clip["scene_id"]
        assert clip["id"] == spec["clip"]
        for track in clip["tracks"]:
            assert len(track["keyframes"]) == spec["count"]
            assert all(min(key["transform"]["scale"]) > 0 for key in track["keyframes"])


def test_water_handoff(story):
    assert story.drop(1, story.COUNT) == pytest.approx(story.drop(2, 1))
    assert story.drop(1, 17)[0] > 0 > story.drop(1, 48)[0]
    assert story.drop(1, 34)[1] > story.drop(1, 17)[1]
    assert story.drop(2, 15)[:2] == pytest.approx((0, 0.51))
    assert story.drop(2, 19)[2] < 0.01


def test_voice_timing(story):
    for file, start, side in story.LINES:
        levels = story.envelope(Path(file))
        assert start >= 1 and start + len(levels) - 1 <= story.COUNT
        assert side in (-1, 1) and max(levels) == 1

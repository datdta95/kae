from array import array
from math import isfinite

from examples.bunny import animate, audio
from kae.animation.direction import Direction, compile_direction


def test_bunny_script_and_scene_boundaries():
    script = audio.read_script(animate.BASE / "story.txt")
    assert [len(s) for s in script] == [20, 22, 26, 24, 25, 14]
    assert list(audio.BOUNDARIES) == [*animate.SCENES, 300]
    assert {row.speaker for scene in script for row in scene} == set(audio.VOICES)


def test_bunny_animation_plans():
    scene_frames = [0] * 6
    pose = {}
    for part in range(30):
        samples = compile_direction(Direction.model_validate(animate.make_plan(part)))
        for frame in range(240):
            time = part * 10 + frame / 24
            values = animate.curves(time, samples, frame, [], array("h"))
            assert len(values) == 28 and all(isfinite(x) for x in values)
            scene_frames[values[1] - 1] += 1
            if not frame % 24:
                pose[int(time)] = values
    assert scene_frames == [1200, 1200, 1320, 1440, 1440, 600]
    assert pose[30][11] == 0 < pose[57][11]
    assert pose[233][10] < pose[241][10] < pose[260][10]
    assert pose[282][15] > 0

from math import isfinite

import pytest

from examples.moon_birds import BirdStyle, Cue, birds


def build(levels, **options):
    parts = []

    def part(mat, x, y, z, w, d, h, angle=0, move=None, kind="sphere"):
        parts.append((mat, x, y, z, w, d, h, angle, move, kind))

    birds(part, levels, **options)
    return parts


def silence():
    return {-1: [0.0] * 216, 1: [0.0] * 216}


def test_default_palette_mirror_and_repeatable_motion():
    first = build(silence())
    second = build(silence())
    assert len(first) == 38
    for left, right in zip(first[:19], first[19:], strict=True):
        assert left[1] == pytest.approx(-right[1])
        assert left[2:7] == right[2:7]
        assert left[7] == -right[7]
    assert [(p[0], p[1:4]) for p in first if p[0] in {"peach", "blue"}][::3] == [
        ("peach", (-1.33, 0, 1.09)),
        ("blue", (1.33, 0, 1.09)),
    ]
    for one, two in zip(first, second, strict=True):
        assert one[:8] == two[:8]
        assert one[9] == two[9] == "sphere"
        for frame in range(1, 217):
            motion = one[8](frame)
            assert motion == two[8](frame)
            assert all(map(isfinite, motion))
            assert min(motion[4:]) > 0


def test_wav_amplitude_opens_only_the_corresponding_beak_at_that_frame():
    levels = silence()
    levels[-1][32] = 0.5
    levels[-1][33] = 1.0
    neutral = build(silence())
    talking = build(levels)
    lower_left = talking[18][8]
    lower_left_rest = neutral[18][8]
    assert lower_left(32) == lower_left_rest(32)
    assert lower_left(33)[2] - lower_left_rest(33)[2] == pytest.approx(-0.0535)
    assert lower_left(34)[2] - lower_left_rest(34)[2] == pytest.approx(-0.107)
    assert lower_left(35) == lower_left_rest(35)
    assert talking[37][8](34) == neutral[37][8](34)


def test_blink_jump_and_landing():
    parts = build(silence())
    eye, body, wing, foot = (parts[i][8] for i in (7, 1, 3, 10))
    assert eye(19)[5] < eye(22)[5] / 8
    assert body(124)[2] < body(108)[2]
    assert body(141)[2] > body(124)[2] + 0.65
    assert max(abs(wing(f)[3]) for f in range(136, 147)) > 25
    assert foot(124)[2] == pytest.approx(0)
    assert foot(141)[2] > 0.65
    assert foot(161)[2] == pytest.approx(0)
    assert body(161)[5] < body(174)[5]


def test_custom_palette_and_rest_position():
    style = BirdStyle("custom-feathers", "custom-wing", (-5, 2, 3), beak="custom-beak")
    normal = build(silence())
    custom = build(silence(), styles={-1: style})
    assert custom[1][:4] == ("custom-feathers", -5, 2, 3)
    assert custom[3][0] == "custom-wing"
    assert custom[18][0] == "custom-beak"
    assert custom[1][8](141) == normal[1][8](141)
    assert custom[20][:8] == normal[20][:8]


@pytest.mark.parametrize(
    "levels",
    [
        {1: [0.0] * 216},
        {-1: [0.0] * 215, 1: [0.0] * 216},
        {-1: [float("nan")] * 216, 1: [0.0] * 216},
        {-1: [0.0] * 216, 1: [1.1] * 216},
    ],
)
def test_invalid_level_data_fails_before_emitting_parts(levels):
    emitted = []
    with pytest.raises(ValueError, match="216 amplitudes"):
        birds(lambda *args: emitted.append(args), levels)
    assert emitted == []


def test_cues_follow_independent_smooth_world_paths_and_hold_ends():
    levels = {-1: [0] * 16, 1: [0] * 16}
    left = [Cue(3, x=-0.2, z=0.2), Cue(11, x=1.4, z=-0.2, wing=40)]
    parts = build(levels, cues={-1: left, 1: [Cue(1, x=0.3, z=0.4, wing=15)]})
    body_left, wing_left, foot_left, body_right, wing_right = (
        parts[i][8] for i in (1, 3, 10, 20, 22)
    )
    assert body_left(1) == body_left(3)
    assert body_left(5)[0] == pytest.approx(0.05)  # Smoothstep at t=0.25.
    assert body_left(7)[2] == pytest.approx(0)
    assert body_left(11) == body_left(16)
    assert body_left(16)[::2][:2] == pytest.approx((1.4, -0.2))
    assert foot_left(16)[2] == pytest.approx(-0.2)
    assert wing_left(7)[3] == pytest.approx(-20)
    assert body_right(1) == body_right(16)
    assert body_right(16)[::2][:2] == pytest.approx((0.3, 0.4))
    assert wing_right(7)[3] == pytest.approx(15)


def test_gaze_moves_pupils_and_glints_in_world_axes_without_moving_eye_base():
    levels = {-1: [0] * 5, 1: [0] * 5}
    schedule = [Cue(1), Cue(5, look_x=1, look_z=-1)]
    parts = build(levels, cues={-1: schedule, 1: schedule})
    for offset in (0, 19):
        eye, pupil, glint = (parts[i + offset][8] for i in (6, 7, 8))
        assert eye(1) == eye(5)
        for detail in (pupil, glint):
            assert detail(3)[0] - detail(1)[0] == pytest.approx(0.019)
            assert detail(5)[0] - detail(1)[0] == pytest.approx(0.038)
            assert detail(5)[2] - detail(1)[2] == pytest.approx(-0.034)


def test_cue_expressions_blend_and_keep_blinks_and_dialogue():
    levels = {-1: [0.0] * 40, 1: [0.0] * 40}
    levels[1][6] = 1.0
    schedule = [
        Cue(1),
        Cue(9, emotion="surprise"),
        Cue(25, emotion="happy"),
        Cue(40, emotion="sad"),
    ]
    parts = build(levels, cues={-1: schedule})
    eye, cheek, left_beak, right_body, right_beak = (
        parts[i][8] for i in (6, 9, 18, 20, 37)
    )
    assert eye(1)[5] < eye(5)[5] < eye(9)[5]
    assert eye(19)[5] < eye(17)[5] / 5
    assert eye(40)[5] < eye(25)[5] < eye(1)[5]
    assert cheek(25)[2] > cheek(1)[2] > cheek(40)[2]
    assert left_beak(9)[2] < left_beak(1)[2]
    assert right_beak(7)[2] < right_beak(6)[2]
    assert right_body(1) == right_body(40)


@pytest.mark.parametrize(
    "cues",
    [
        [],
        {0: [Cue(1)]},
        {-1: None},
        {-1: "invalid"},
        {-1: [{"frame": 1}]},
        {-1: [Cue(True)]},
        {-1: [Cue(0)]},
        {-1: [Cue(4)]},
        {-1: [Cue(2), Cue(1)]},
        {-1: [Cue(1), Cue(1)]},
        {-1: [Cue(1, x=float("nan"))]},
        {-1: [Cue(1, z=float("inf"))]},
        {-1: [Cue(1, look_z=1.01)]},
        {-1: [Cue(1, look_x="1")]},
        {-1: [Cue(1, emotion="unknown")]},
        {1: [Cue(1, wing=float("inf"))]},
    ],
)
def test_bad_cue_schedules_are_rejected_before_any_parts(cues):
    emitted = []
    with pytest.raises(ValueError, match="cue"):
        birds(lambda *args: emitted.append(args), {-1: [0] * 3, 1: [0] * 3}, cues=cues)
    assert emitted == []


@pytest.mark.parametrize("levels", [{-1: [], 1: []}, {-1: [0, 0], 1: [0]}])
def test_authored_cues_require_equal_nonempty_audio_tracks(levels):
    with pytest.raises(ValueError, match="equal nonempty"):
        build(levels, cues={})

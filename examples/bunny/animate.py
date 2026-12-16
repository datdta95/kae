"""Compile short KAE action plans, then render the Bunny preview in ten-second pieces."""

from pathlib import Path
import json
import math
import subprocess
from concurrent.futures import ThreadPoolExecutor
import os
import wave
import sys
from array import array
from bisect import bisect_right

BASE = Path(__file__).resolve().parent
FOLDER = Path(os.environ.get("BUNNY_WORK", "/tmp/bunny")).resolve()
FPS = 24
SCENES = [0, 50, 100, 155, 215, 275]
# World-space positions at arrival and departure.
MOVES = {
    0: ("bunny", -7.0, -4.25, 181, 240),
    1: ("bunny", -4.25, -1.42, 1, 104),
    3: ("bunny", -1.42, -2.12, 28, 142),
    5: ("bunny", -2.12, -0.84, 1, 131),
    9: ("bunny", -0.84, -0.36, 171, 240),
    10: ("bunny", -3.98, -1.82, 1, 165),
    15: ("bunny", -1.82, -1.56, 1, 115),
    21: ("bunny", -1.56, -1.72, 121, 240),
}
HOPS = [
    (1, 114, 127, 0.35),
    (1, 132, 146, 0.47),
    (1, 150, 166, 0.32),
    (2, 123, 137, 0.19),
    (4, 78, 91, 0.21),
    (8, 9, 28, 0.33),
    (9, 17, 31, 0.17),
    (10, 169, 186, 0.33),
    (14, 171, 188, 0.34),
    (15, 205, 222, 0.33),
    (16, 128, 151, 0.31),
    (16, 167, 185, 0.27),
    (16, 201, 221, 0.34),
    (21, 34, 54, 0.21),
    (23, 116, 132, 0.15),
]


def make_plan(i: int) -> dict:
    last = -7.0
    for j, (_, _, end, _, _) in MOVES.items():
        if j < i:
            last = end
    # The new forest shot begins on a wide establishing view.
    x = MOVES[i][1] if i in MOVES else last
    tx = 1.85 if i >= 10 else 11.0
    actions = []
    if i in MOVES:
        who, _, end, a, b = MOVES[i]
        actions.append(dict(kind="walk", actor=who, start=a, end=b, x=end))
    for j, a, b, h in HOPS:
        if j == i:
            actions.append(dict(kind="jump", actor="bunny", start=a, end=b, height=h))
    if i == 10:
        actions.append(dict(kind="walk", actor="teddy", start=112, end=170, x=1.85))
        tx = 5.98
    if i in (12, 24):
        actions.append(
            dict(
                kind="jump",
                actor="teddy",
                start=210 if i == 12 else 125,
                end=230 if i == 12 else 147,
                height=0.24,
            )
        )
    for actor in ["bunny", "teddy"]:
        actions.append(
            dict(kind="look_at", actor=actor, target="star", start=1, end=240)
        )
    if i == 23:
        actions.append(
            dict(kind="pick_up", actor="bunny", prop="star", start=163, end=234)
        )
    return dict(
        schema_version=1,
        duration_frames=240,
        actors=dict(bunny=x, teddy=tx),
        props=dict(star=[1.36 if i < 10 else 0.0, 1.25]),
        actions=actions,
    )


def compile_plan(i: int) -> dict:
    request = make_plan(i)
    text = json.dumps(request, indent=2)
    (FOLDER / f"plan-{i:02}.json").write_text(text)
    result = subprocess.run(
        ["kae", "direction", "compile", "--json"],
        input=text,
        text=True,
        capture_output=True,
    )
    if result.returncode:
        raise RuntimeError(result.stdout + result.stderr)
    return json.loads(result.stdout)["data"]


def ease(a: float, b: float, t: float) -> float:
    x = max(0, min(1, (t - a) / (b - a)))
    return x * x * (3 - 2 * x)


def curves(t: float, m: dict, f: int, lines: list, pcm: array) -> list:
    def s(a, b):
        return ease(a, b, t)

    def span(a, b, r=0.65):
        return s(a, a + r) - s(b - r, b)

    scene = bisect_right(SCENES, t)
    b = m["actors"]["bunny"][f]
    teddy = m["actors"]["teddy"][f]
    bx = b["x"]
    tx = teddy["x"]
    walk = (
        span(7.5, 14.4)
        + span(31, 36)
        + span(50, 55.5)
        + span(97, 107)
        + span(149.65, 167.5)
        + span(211, 218)
    )
    hop = walk * 0.32 * abs(math.sin(3.38 * t))
    bz = b["z"] + hop
    tz = teddy["z"] + 0.091 * walk * abs(math.cos(4 * t))
    scroll = (
        1.1 * s(7, 14)
        + 1.4 * s(28, 36)
        + 0.92 * s(50, 55)
        + 1.15 * s(100, 107)
        + 5 * s(150, 167)
        + 1.72 * s(211, 218)
    )
    # The star changes from a distant sparkle to a speaking character.
    rise = s(252.8, 259.2)
    lift = s(236.75, 239.5)
    sx = (1.43 + 0.065 * math.sin(t * 1.8)) if scene <= 2 else -0.03
    if scene == 3:
        sx = -0.03 - 2.34 * (1 - s(100, 106.9))
    if scene >= 5:
        sx = -0.03 - 0.19 * lift + 0.76 * rise + 0.51 * math.sin(rise * 2 * math.pi)
    sy = 0.92 + 0.057 * math.sin(t * 2.3) + 0.76 * s(59, 63)
    if scene >= 3:
        sy = 1.76 + 0.13 * math.sin(t * 2.6)
    if scene >= 5:
        held = m["props"]["star"][f][0] if t < 240 else -1.07
        sx += 0.13 * held * (1 - rise)
        sy += 0.80 * lift + 2.27 * rise
    r = (0.194 * s(39.3, 41) + 0.514 * s(54.5, 57.6)) * (1 + 0.033 * math.sin(3.5 * t))
    if scene == 3:
        r *= 0.92
    if scene >= 5:
        r *= 1 + 0.12 * s(245, 252) - 0.27 * rise
    shine = 0.37 + 0.22 * math.sin(3 * t) + 0.52 * span(245, 262)
    mood = 1 - 2 * span(59, 81, 1) - 2 * span(140, 143.8) - 2 * span(177, 183)
    voice = dict(bunny=0, star=0, teddy=0)
    line = next((entry for entry in lines if entry["start"] <= t < entry["end"]), None)
    if line and line["speaker"] in voice:
        pos = int(t * 24000)
        samples = pcm[pos : pos + 1600]
        voice[line["speaker"]] = min(
            1, math.sqrt(sum(x * x for x in samples) / max(len(samples), 1)) / 4410
        )
    # Gentle tracking and distinct close-ups on dialogue beats.
    zoom = 1.0
    center = 0.0
    height = 3.0

    def focus(a, b, x, y, k, transition=1.7):
        nonlocal zoom, center, height
        blend = span(a, b, transition)
        zoom += (k - 1) * blend
        center += x * blend
        height += (y - 3) * blend

    focus(0, 9, 0.5, 3.38, 1.08, 2.5)
    focus(13, 23, bx, 2.34, 1.38)
    focus(22.9, 28, 0.55, 2.73, 1.04)
    focus(29, 38, -1.46, 2.36, 1.26)
    focus(40, 49, 0.08, 2.04, 1.18)
    focus(52, 62, 0.36, 2.14, 1.19)
    focus(60, 66, 1.26, 2.15, 1.36)
    focus(66, 70.2, -0.75, 2.49, 1.25)
    focus(70.2, 77.4, 1.13, 2.2, 1.32)
    focus(77.5, 90, 0.28, 2.18, 1.31)
    focus(90, 99, 0.31, 2.21, 1.21)
    focus(108, 117.7, 0.39, 2.17, 1.23)
    focus(118, 123, -0.96, 2.24, 1.32)
    focus(123.2, 130.6, 1.30, 2.29, 1.31)
    focus(131, 141, 0.78, 2.28, 1.26)
    focus(141, 148, 0.04, 2.13, 1.24)
    focus(155, 167, -0.55, 2.55, 1.08)
    focus(167, 177, 0.0, 2.14, 1.27)
    focus(177, 188, 0.08, 2.19, 1.31)
    focus(188, 197, 0.08, 2.35, 1.13)
    focus(197, 212, 0.15, 3.08, 1.01)
    focus(221, 228, 0, 3.44, 1.13)
    focus(228.4, 236, 0.11, 2.18, 1.34)
    focus(236, 246, 0.0, 2.3, 1.23)
    focus(246, 253, -0.51, 2.58, 1.19)
    focus(257, 265, 0.23, 3.14, 1.03)
    focus(271, 275, 0.28, 3.17, 1.04)
    focus(275.1, 286, 0, 2.93, 1.035)
    focus(286, 299.8, 0.08, 3.13, 1.02)

    def gaze(x, y, actor):
        if t < 39:
            return (0.7, 0.47 * math.sin(1.2 * t))
        if t < 100:
            return (actor["look_x"], actor["look_z"] * 0.82)
        other = tx if x == bx else bx
        if line and line["speaker"] in ("bunny", "teddy") and 107 < t < 235:
            return (math.copysign(0.8, other - x), 0.05)
        dx = sx - x
        dy = sy - y
        length = max(0.01, math.hypot(dx, dy))
        return (dx / length, dy / length)

    gx, gy = gaze(bx, 2.47 + bz, b)
    hx, hy = gaze(tx, 2.54 + tz, teddy)
    if 196 < t < 215:
        gy = hy = 0.9
    if t < 215:
        height = max(height, 4.24 - 3 / zoom)
    return [
        t,
        scene,
        120 * zoom,
        center,
        height,
        bx,
        bz,
        tx,
        tz,
        sx,
        sy,
        r,
        voice["bunny"],
        voice["teddy"],
        voice["star"],
        span(20.6, 27)
        + span(108, 111)
        + span(264.4, 269)
        + span(281, 286)
        + span(293, 299.8),
        span(112, 116)
        + span(128, 131)
        + span(239.7, 246.7)
        + span(266, 271)
        + span(283, 286)
        + span(294, 299.8),
        span(105.5, 146, 2) + span(191, 212, 2),
        span(102, 112),
        span(236, 257, 2),
        mood,
        scroll,
        walk,
        shine,
        gx,
        gy,
        hx,
        hy,
    ]


def video(i: int) -> None:
    name = f"part-{i:02}"
    path = FOLDER / (name + ".mp4")
    with (
        open(FOLDER / (name + ".txt"), "rb") as coords,
        subprocess.Popen(
            [str(FOLDER / "forest")], stdin=coords, stdout=subprocess.PIPE
        ) as renderer,
    ):
        subprocess.run(
            [
                "ffmpeg",
                "-loglevel",
                "error",
                "-y",
                "-f",
                "rawvideo",
                "-pixel_format",
                "rgb24",
                "-video_size",
                "1280x720",
                "-framerate",
                str(FPS),
                "-i",
                "-",
                "-an",
                "-pix_fmt",
                "yuv420p",
                "-c:v",
                "libx264",
                "-threads",
                "2",
                "-crf",
                "16",
                "-preset",
                "veryfast",
                str(path),
            ],
            stdin=renderer.stdout,
            check=True,
        )
        if renderer.wait():
            raise RuntimeError(name)
    print(name, flush=True)


def main() -> None:
    FOLDER.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "g++",
            "-O3",
            "-ffast-math",
            "-std=c++17",
            str(BASE / "forest.cpp"),
            "-o",
            str(FOLDER / "forest"),
        ],
        check=True,
    )
    lines = json.loads((FOLDER / "lines.json").read_text())
    with wave.open(str(FOLDER / "dialogue.wav")) as sound:
        pcm = array("h", sound.readframes(sound.getnframes()))
    with ThreadPoolExecutor(4) as pool:
        for i, plan in enumerate(pool.map(compile_plan, range(30))):
            with open(FOLDER / f"part-{i:02}.txt", "w") as output:
                for f in range(FPS * 10):
                    print(
                        *curves(10 * i + f / FPS, plan, f * (24 // FPS), lines, pcm),
                        file=output,
                    )
    if "--plan" in sys.argv:
        return
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(video, range(30)))


if __name__ == "__main__":
    main()

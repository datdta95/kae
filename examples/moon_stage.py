"""Reusable night garden and audio envelopes for KAE CLI examples."""

import wave
from array import array
from math import sqrt
from pathlib import Path
from random import Random
from typing import Callable


def envelope(path: Path, fps: int = 24) -> list[float]:
    """Measure normalized energy at exact frame boundaries, including partial frames."""
    if fps < 1:
        raise ValueError("Positive fps required")
    with wave.open(str(path), "rb") as audio:
        if audio.getsampwidth() != 2 or audio.getnchannels() != 1:
            raise ValueError("Expected mono PCM16")
        rate = audio.getframerate()
        samples = array("h", audio.readframes(audio.getnframes()))
    levels = []
    for frame in range((len(samples) * fps + rate - 1) // rate):
        window = samples[frame * rate // fps : (frame + 1) * rate // fps]
        power = sum(x * x for x in window) / max(1, len(window))
        levels.append(sqrt(power))
    peak = max(levels, default=0) or 1
    return [sqrt(x / peak) if x > peak * 0.035 else 0.0 for x in levels]


def garden(part: Callable, seed: int = 71) -> None:
    """Arrange the sky, hills and a flower border around the stage."""
    rng = Random(seed)
    part("sky", 0, 6, 2, 40, 0.5, 25, kind="box")
    for i in range(58):
        x, z = rng.uniform(-6, 6), rng.uniform(1.4, 5.4)
        if (x + 3.65) ** 2 + (z - 3.95) ** 2 < 0.64:
            continue
        r = rng.uniform(0.019, 0.066)
        part("cream" if i % 3 else "light", x, 5, z, r, 0.04, r)
        if i % 9 == 0:
            part("cream", x, 4.98, z, 0.022, 0.035, 0.18)
            part("cream", x, 4.98, z, 0.14, 0.035, 0.022)
    part("cream", -3.65, 4, 3.95, 1.11, 0.19, 1.11)
    for x, z, r in [(-3.86, 4.08, 0.19), (-3.58, 3.64, 0.14), (-3.72, 3.74, 0.076)]:
        part("honey", x, 3.91, z, r, 0.045, r)
    for x, z in [(-3.25, 3.52), (3.6, 3.27), (-5.4, 2.7)]:
        for j in (-1, 0, 1):
            part(
                "mist",
                x + j * 0.4,
                3.55,
                z + 0.1 * (j == 0),
                1,
                0.3,
                0.28 + 0.23 * (j == 0),
            )
    for i in range(9):
        part("far", i * 1.6 - 6, 3, -0.55, 4, 1, rng.uniform(2.5, 5))
    for i in range(7):
        part("lake", i * 1.8 - 5, 2, -1, 3.5, 1.1, rng.uniform(2.7, 4.2))
    part("teal", 0, 0, -0.59, 11, 5, 2.1)
    for side in (-1, 1):
        for i in range(7):
            part(
                ["leaf", "teal", "lake"][i % 3],
                side * (1.98 + i * 0.24),
                -0.95,
                0.14 + i * 0.08,
                0.38,
                0.35,
                0.82 + i * 0.13,
                side * (i * 21 % 87 - 34),
            )
        for i in range(3):
            x = side * (2.04 + i * 0.52)
            z = 0.31 + i * 0.24
            part("leaf", x, -1.21, z - 0.23, 0.035, 0.04, 0.49)
            for a in (0, 60, 120):
                part(("cream", "pink", "honey")[i], x, -1.28, z, 0.12, 0.08, 0.34, a)
            part("sun", x, -1.35, z, 0.129, 0.09, 0.129)
        for i in range(9):
            part(
                "leaf",
                side * rng.uniform(0.32, 1.8),
                -1.52,
                rng.uniform(0.18, 0.32),
                0.112,
                0.11,
                0.042,
            )

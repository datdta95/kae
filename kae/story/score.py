"""Small deterministic Foley and music bed for a 24 fps rehearsal."""

from array import array
from math import sin, tau, exp
from random import Random
import sys
from pydantic import Field
from ..scene.geometry import Data


class Score(Data):
    birds: float = Field(default=0, ge=0, le=1, exclude_if=lambda v: not v)
    foley: float = Field(default=0, ge=0, le=1, exclude_if=lambda v: not v)
    music: float = Field(default=0.34, ge=0, le=1)
    steps: float = Field(default=0.6, ge=0, le=1)
    ambience: float = Field(default=0.3, ge=0, le=1)
    seed: int = Field(default=1, ge=0, le=2**32 - 1)


def mix(
    buf: bytearray,
    rate: int,
    settings: Score,
    lines: list[dict],
    steps: list[int],
    events: list[dict] | None = None,
) -> bytes:
    pcm = array("h", buf)
    if sys.byteorder != "little":
        pcm.byteswap()
    rng = Random(settings.seed)
    bed = [0.0] * len(pcm)
    # Original pentatonic bell phrase, gently damped harmonics.
    notes = (60, 67, 69, 64, 62, 67, 72, 69, 64, 67, 62, 60)
    beat = round(rate * 0.56)
    if settings.music:
        for i, start in enumerate(range(0, len(bed), beat)):
            freq = 440 * 2 ** ((notes[i % len(notes)] - 69) / 12)
            for j in range(min(beat * 2, len(bed) - start)):
                t = j / rate
                angle = tau * t * freq
                bed[start + j] += (
                    settings.music
                    * 2800
                    * min(1, t * 70)
                    * exp(-4 * t)
                    * (sin(angle) + 0.24 * sin(angle * 2.01) + 0.3 * sin(angle * 0.5))
                )
    if settings.steps:
        for frame in steps:
            start = (frame - 1) * rate // 24
            for j in range(min(rate // 6, len(bed) - start)):
                t = j / rate
                bed[start + j] += (
                    settings.steps
                    * 5200
                    * min(1, t * 200)
                    * exp(-32 * t)
                    * (sin(tau * t * (139 - 230 * t)) + 0.31 * rng.uniform(-1, 1))
                )
    if settings.birds:
        # A pair of rising whistles with a seeded interval between calls.
        start = rate // 3
        while start < len(bed):
            for offset, hz in ((0, 1530), (rate // 5, 1890)):
                for j in range(min(rate // 7, len(bed) - start - offset)):
                    t = j / rate
                    bed[start + offset + j] += (
                        settings.birds
                        * 1550
                        * sin(7 * t * tau / 2) ** 2
                        * sin(tau * t * (hz + 1750 * t))
                    )
            start += rng.randrange(3 * rate, 6 * rate)
    if settings.foley:
        for event in events or []:
            hz = {"pick_up": 620, "give": 810, "drop": 195}.get(event["type"])
            if not hz:
                continue
            start = ((event["start"] + event["end"]) // 2 - 1) * rate // 24
            for j in range(min(rate // 5, len(bed) - start)):
                t = j / rate
                bed[start + j] += (
                    settings.foley
                    * 3700
                    * min(1, t * 280)
                    * exp(-26 * t)
                    * (sin(tau * t * hz) + 0.27 * rng.uniform(-1, 1))
                )
    wind = 0.0
    duck = 1.0
    spoken = {f for line in lines for f in range(line["start"], line["end"] + 1)}
    for i, value in enumerate(pcm):
        wind = 0.976 * wind + 0.024 * rng.uniform(-1, 1)
        t = i / rate
        target = 0.26 if 1 + i * 24 // rate in spoken else 1.0
        duck += (target - duck) * min(1.0, (55 if target < duck else 9) / rate)
        bed[i] += settings.ambience * wind * 3000 * (0.7 + 0.3 * sin(tau * 0.28 * t))
        level = min(1.0, t * 16, (len(pcm) - 1 - i) * 6 / rate)
        pcm[i] = round(max(-32768, min(32767, value * 0.89 + bed[i] * duck * level)))
    if sys.byteorder != "little":
        pcm.byteswap()
    return pcm.tobytes()

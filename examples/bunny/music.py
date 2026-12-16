"""Synthesize the original Bunny music-box score and mix it under the dialogue."""

import argparse
from array import array
from dataclasses import dataclass
import json
from math import exp, isfinite, pi, sin, tau
from pathlib import Path
from random import Random
import sys
from tempfile import TemporaryDirectory
import wave

RATE = 24_000
FRAMES = 300 * RATE
BOUNDARIES = (0, 50, 100, 155, 215, 275, 300)
MUSIC_GAIN_IN_SPEECH = 0.24


@dataclass(frozen=True)
class Theme:
    bpm: int
    tonic: int
    chords: tuple[int, ...]
    # Beat, scale offset in semitones, ringing time in beats.
    tune: tuple[tuple[float, int, float], ...]


THEMES = (
    Theme(
        76, 60, (0, 5, 2, 7), ((0, 4, 1.1), (1, 7, 0.7), (1.75, 9, 0.8), (3, 7, 1.2))
    ),
    Theme(68, 57, (0, 8, 5, 7), ((0, 7, 1.8), (1.5, 10, 1), (2.75, 12, 1.4))),
    Theme(
        78,
        62,
        (0, 7, 5, 0),
        ((0, 4, 0.8), (0.75, 7, 0.8), (2, 11, 1.2), (3.25, 9, 0.65)),
    ),
    Theme(82, 64, (0, 5, 9, 7), ((0, 7, 1), (1, 9, 0.8), (2, 12, 0.9), (3, 11, 1.1))),
    Theme(
        70,
        60,
        (0, 9, 5, 7),
        ((0, 12, 1.4), (1.25, 16, 0.9), (2.5, 19, 1.1), (3.5, 17, 1.1)),
    ),
    Theme(64, 60, (0, 5, 7, 0), ((0, 7, 1.3), (1, 9, 0.9), (2, 4, 1), (3, 0, 1.4))),
)


def frequency(midi: int) -> float:
    return 440 * 2 ** ((midi - 69) / 12)


def bell(track: array, time: float, span: float, midi: int, volume: float) -> None:
    start = round(time * RATE)
    count = min(round(span * RATE), len(track) - start)
    step = tau * frequency(midi) / RATE
    fade_in = 0.013 * RATE
    fade_out = 0.06 * RATE
    for i in range(count):
        phase = i * step
        taper = min(1, i / fade_in, (count - i - 1) / fade_out)
        body = sin(phase) + 0.22 * sin(2 * phase) + 0.08 * sin(3.01 * phase)
        track[start + i] += volume * taper * exp(-3.1 * i / count) * body


def music() -> array:
    track = array("f", [0]) * FRAMES
    for theme, (start, end) in zip(
        THEMES, zip(BOUNDARIES, BOUNDARIES[1:]), strict=True
    ):
        beat = 60 / theme.bpm
        bar_time = 4 * beat
        for bar in range(int((end - start) / bar_time) + 1):
            at = start + 0.3 + bar * bar_time
            remaining = end - at - 0.22
            if remaining <= 0:
                break
            chord = theme.tonic + theme.chords[bar % len(theme.chords)]
            if bar % 4 != 2:
                bell(track, at, min(2.6 * beat, remaining), chord - 12, 0.025)
                bell(
                    track, at + 0.05, min(2 * beat, remaining - 0.05), chord - 5, 0.012
                )
            for index, (offset, note, length) in enumerate(theme.tune):
                if (bar % 4 == 2 and index != 0) or offset * beat >= remaining:
                    continue
                # Answer each phrase with a gentler interval and leave a rest every third bar.
                interval = note if bar % 2 == 0 or index < 2 else note - 5
                bell(
                    track,
                    at + beat * offset,
                    min(length * beat, remaining - offset * beat),
                    theme.tonic + interval,
                    0.046 if index == 0 else 0.039,
                )
        fade_in = round(1.25 * RATE)
        fade_out = round((4.5 if end == 300 else 2.1) * RATE)
        for i in range(fade_in):
            track[start * RATE + i] *= i / fade_in
        for i in range(fade_out):
            track[end * RATE - i - 1] *= i / fade_out
    return track


def chirp(track: array, start: float, length: float, low: float, high: float) -> None:
    at, count = round(start * RATE), round(length * RATE)
    for i in range(count):
        phase = i / count
        cycle = (low * phase + (high - low) * phase * phase / 2) * length
        envelope = sin(pi * phase) ** 2
        track[at + i] += (
            0.058 * envelope * (sin(tau * cycle) + 0.13 * sin(2 * tau * cycle))
        )


def effects() -> array:
    track = array("f", [0]) * FRAMES
    for call in (5.8, 6.42, 7.03, 7.65, 23.6):
        chirp(track, call, 0.14, 1850, 3020)
        chirp(track, call + 0.18, 0.16, 2640, 1910)
    for at in (40.3, 57, 226, 248, 279):
        for delay, note, volume in (
            (0, 76, 0.07),
            (0.11, 83, 0.047),
            (0.24, 88, 0.034),
        ):
            bell(track, at + delay, 0.79, note, volume)
    rng = Random(251)
    slow = low = 0.0
    for i in range(5 * RATE):
        phase = i / (5 * RATE)
        sample = rng.uniform(-1, 1)
        slow += 0.018 * (sample - slow)
        low += 0.13 * (sample - low)
        swell = sin(pi * phase) ** 2 * (0.7 + 0.3 * sin(tau * 3 * phase) ** 2)
        track[251 * RATE + i] += 0.19 * swell * (low - slow)
    return track


def ducking(path: Path) -> array:
    lines = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(lines, list) or not lines:
        raise ValueError("lines.json must contain dialogue intervals")
    duck = array("f", [1]) * FRAMES
    attack, release = int(0.14 * RATE), int(0.36 * RATE)
    previous_end = 0.0
    for line in lines:
        if not isinstance(line, dict):
            raise ValueError("Every dialogue interval must be an object")
        a, b = line.get("start"), line.get("end")
        if (
            not all(isinstance(v, (int, float)) and isfinite(v) for v in (a, b))
            or not previous_end <= a < b <= 300
        ):
            raise ValueError(
                "Dialogue intervals must be ordered, nonoverlapping and inside 0–300s"
            )
        previous_end = b
        start, end = round(a * RATE), round(b * RATE)
        for index in range(max(0, start - attack), min(FRAMES, end + release)):
            ramp = max(0, (start - index) / attack, (index - end) / release)
            gain = MUSIC_GAIN_IN_SPEECH + (1 - MUSIC_GAIN_IN_SPEECH) * ramp
            duck[index] = min(duck[index], gain)
    return duck


def dialogue(path: Path) -> array:
    with wave.open(str(path), "rb") as source:
        if (
            source.getnchannels(),
            source.getsampwidth(),
            source.getframerate(),
            source.getnframes(),
        ) != (1, 2, RATE, FRAMES):
            raise ValueError("dialogue.wav must be 300 seconds of mono PCM16 at 24 kHz")
        pcm = array("h")
        pcm.frombytes(source.readframes(FRAMES))
    if sys.byteorder == "big":
        pcm.byteswap()
    if len(pcm) != FRAMES:
        raise ValueError("dialogue.wav ended early")
    return pcm


def write_mix(folder: Path) -> None:
    speech = dialogue(folder / "dialogue.wav")
    duck = ducking(folder / "lines.json")
    tune, sounds = music(), effects()
    with TemporaryDirectory(prefix=".mix-", dir=folder) as temporary:
        stage = Path(temporary)
        with (
            wave.open(str(stage / "score.wav"), "wb") as score,
            wave.open(str(stage / "mixed.wav"), "wb") as mixed,
        ):
            for target in (score, mixed):
                target.setparams((1, 2, RATE, FRAMES, "NONE", ""))
            for begin in range(0, FRAMES, RATE):
                end = begin + RATE
                stem, combination = array("h"), array("h")
                for voice, bed, fx, gain in zip(
                    speech[begin:end],
                    tune[begin:end],
                    sounds[begin:end],
                    duck[begin:end],
                    strict=True,
                ):
                    stem.append(round(32767 * (bed + fx)))
                    layer = round(32767 * (bed * gain + fx * (0.36 + 0.64 * gain)))
                    # Preserve the voice component even if an effect reaches its headroom.
                    combination.append(
                        voice + max(-32768 - voice, min(32767 - voice, layer))
                    )
                if sys.byteorder == "big":
                    stem.byteswap()
                    combination.byteswap()
                score.writeframesraw(stem.tobytes())
                mixed.writeframesraw(combination.tobytes())
        for name in ("score.wav", "mixed.wav"):
            (stage / name).replace(folder / name)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", type=Path, default=Path("/tmp/bunny"))
    args = parser.parse_args()
    try:
        write_mix(args.folder)
    except (OSError, ValueError, wave.Error) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()

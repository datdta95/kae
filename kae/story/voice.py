"""Run each optional eSpeak synthesis in an isolated process with timed events."""

import json
from pathlib import Path
import subprocess
import sys
import wave


def record(
    path: Path, language: str, text: str, speed: int, pitch: int = 50, spread: int = 50
) -> tuple[int, bytes, list[dict]]:
    try:
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "kae.backends.speech",
                language,
                str(path),
                "--speed",
                str(speed),
                "--pitch",
                str(pitch),
                "--spread",
                str(spread),
                "--phonemes",
            ],
            input=text,
            text=True,
            capture_output=True,
            timeout=25,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ValueError("Unable to run local eSpeak NG") from exc
    if result.returncode:
        raise ValueError(
            "Speech unavailable. Check libespeak-ng1, espeak-ng-data and input text"
        )
    with wave.open(str(path), "rb") as src:
        rate = src.getframerate()
        data = src.readframes(src.getnframes())
    events = json.loads(result.stdout)
    if not events:
        raise ValueError("No phoneme events from eSpeak NG")
    return rate, data, events


def take(root: Path, file: str) -> tuple[int, bytes, list[dict]]:
    """Load an external take and approximate mouth opening from 24 Hz RMS."""
    from array import array
    from io import BytesIO
    from math import sqrt
    from ..backends.audio import _read_source

    try:
        with wave.open(BytesIO(_read_source(root, file)), "rb") as stream:
            rate = stream.getframerate()
            count = stream.getnframes()
            if (
                stream.getnchannels() != 1
                or stream.getsampwidth() != 2
                or not 8000 <= rate <= 48000
                or not 0 < count <= 20 * rate
            ):
                raise ValueError("Expected mono PCM16 at 8–48 kHz up to 20 seconds")
            pcm = stream.readframes(count)
            if len(pcm) != 2 * count:
                raise ValueError("Incomplete voice take")
    except (wave.Error, EOFError) as exc:
        raise ValueError("Expected a PCM WAV voice take") from exc
    samples = array("h", pcm)
    if sys.byteorder != "little":
        samples.byteswap()
    levels = []
    for i in range((count * 24 + rate - 1) // rate):
        window = samples[i * rate // 24 : (i + 1) * rate // 24]
        levels.append(sqrt(sum(x * x for x in window) / len(window)))
    peak = max(levels)
    if peak < 5:
        raise ValueError("Silent voice take")
    marks = []
    for frame, level in enumerate(levels):
        phone = (
            "_"
            if level < max(12, peak * 0.055)
            else "a"
            if level > peak * 0.52
            else "e"
        )
        if not marks or marks[-1]["phone"] != phone:
            marks.append(dict(ms=frame * 1000 // 24, phone=phone))
    marks.append(dict(ms=max(1, count * 1000 // rate), phone="_"))
    return rate, pcm, marks

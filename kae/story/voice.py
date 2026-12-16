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

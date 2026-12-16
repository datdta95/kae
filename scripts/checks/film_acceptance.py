"""Verify a 5-minute KAE splice of [dialogue, yoke, yoke] repeated 50 times."""

import argparse
from array import array
from fractions import Fraction
from hashlib import file_digest
import json
from math import sqrt
from pathlib import Path
import subprocess
import sys

CYCLES = 50
WINDOW = 80  # 10 ms of 8 kHz mono
BLOCK = 600  # six seconds per repetition


def require(valid: bool, message: str) -> None:
    if not valid:
        raise ValueError(message)


def decode(path: Path, *args: str) -> bytes:
    return subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", str(path), *args, "-"],
        check=True,
        stdout=subprocess.PIPE,
        timeout=600,
    ).stdout


def frame_hashes(path: Path) -> list[bytes]:
    data = decode(path, "-map", "0:v:0", "-fps_mode", "passthrough", "-f", "framemd5")
    return [
        line.rsplit(b",", 1)[-1].strip()
        for line in data.splitlines()
        if not line.startswith(b"#")
    ]


def envelope(path: Path) -> list[float]:
    pcm = array(
        "h", decode(path, "-map", "0:a:0", "-ar", "8000", "-ac", "1", "-f", "s16le")
    )
    if sys.byteorder != "little":
        pcm.byteswap()
    return [
        sqrt(sum(x * x for x in pcm[i : i + WINDOW]) / WINDOW)
        for i in range(0, len(pcm) - WINDOW + 1, WINDOW)
    ]


def correlation(reference: list[float], signal: list[float], offset: int) -> float:
    # Only compare the interior, avoiding the transitions into and out of AAC.
    pairs = list(
        zip(reference[10:290], signal[10 + offset : 290 + offset], strict=True)
    )
    energy = sqrt(sum(x * x for x, _ in pairs) * sum(y * y for _, y in pairs))
    return sum(x * y for x, y in pairs) / energy if energy else 0.0


def audio_metrics(reference: list[float], signal: list[float]) -> dict:
    require(len(reference) >= 300 and len(signal) >= CYCLES * BLOCK, "Truncated audio")
    scores = []
    silence = []
    for i in range(CYCLES):
        section = signal[i * BLOCK : (i + 1) * BLOCK]
        score, lag = max(
            (correlation(reference, section, j), j) for j in range(-10, 11)
        )
        require(
            lag == 0 and score >= 0.98,
            f"Cycle {i + 1}: offset {lag * 10} ms, correlation {score:.4f}",
        )
        quiet = max(section[310:590])
        require(quiet <= 16, f"Cycle {i + 1}: unexpected sound in the silent segment")
        scores.append(score)
        silence.append(quiet)
    return dict(
        cycles=CYCLES,
        winning_offset_ms=0,
        step_ms=10,
        search_radius_ms=100,
        min_envelope_similarity=min(scores),
        max_silent_rms_pcm16=max(silence),
    )


def verify(dialogue: Path, yoke: Path, movie: Path) -> dict:
    probe = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(movie)],
        timeout=60,
    )
    video, audio = json.loads(probe)["streams"]
    require(
        (video["codec_name"], video["width"], video["height"], video["r_frame_rate"])
        == ("h264", 1920, 1080, "24/1"),
        "Unexpected video format",
    )
    require(
        (audio["codec_name"], audio["sample_rate"], audio["channels"])
        == ("aac", "48000", 2),
        "Unexpected audio format",
    )
    for stream in (video, audio):
        require(
            stream["start_pts"] == 0
            and Fraction(stream["time_base"]) * stream["duration_ts"] == 300,
            "Stream timing mismatch",
        )
    first, second = frame_hashes(dialogue), frame_hashes(yoke)
    require((len(first), len(second)) == (72, 36), "Unexpected source lengths")
    actual = frame_hashes(movie)
    require(
        actual == (first + second + second) * CYCLES,
        "Decoded video frames differ from source sequence",
    )
    metrics = audio_metrics(envelope(dialogue), envelope(movie))
    with movie.open("rb") as stream:
        checksum = file_digest(stream, "sha256").hexdigest()
    return dict(
        frames=len(actual),
        duration_seconds=300,
        clips=150,
        sha256=checksum,
        audio=metrics,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("dialogue", "yoke", "movie"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.dialogue, args.yoke, args.movie), indent=2))

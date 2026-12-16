"""Measure cue gaps and approximate audible gaps in PCM16 dialogue."""

import argparse
import json
import math
import re
import sys
import wave
from array import array
from pathlib import Path


def stamp(value: str) -> int:
    m = re.fullmatch(r"(\d+):([0-5]\d):([0-5]\d)[,.](\d{3})", value.strip())
    if not m:
        raise ValueError(f"Invalid SRT timestamp {value!r}")
    h, minute, second, ms = map(int, m.groups())
    return ((h * 60 + minute) * 60 + second) * 1000 + ms


def measure(srt: Path, audio: Path, threshold: float) -> list[dict]:
    if not -100 <= threshold <= 0:
        raise ValueError("Threshold must be between -100 and 0 dBFS")
    rows = []
    limit = 32768 * 10 ** (threshold / 20)
    with wave.open(str(audio), "rb") as w:
        if w.getsampwidth() != 2 or w.getcomptype() != "NONE":
            raise ValueError("Expected PCM16 WAV")
        rate, channels = w.getframerate(), w.getnchannels()
        hop = max(1, round(rate / 100))
        for block in re.split(
            r"\n[ \t]*\n+", srt.read_text(encoding="utf-8-sig").strip()
        ):
            lines = block.strip().splitlines()
            if len(lines) < 3 or not lines[0].isdigit() or lines[1].count("-->") != 1:
                raise ValueError(f"Invalid cue {len(rows) + 1}")
            start, end = map(stamp, lines[1].split("-->"))
            if start >= end or (rows and start < rows[-1]["start_ms"]):
                raise ValueError(f"Invalid cue order or duration at {lines[0]}")
            if end > round(w.getnframes() * 1000 / rate):
                raise ValueError(f"Cue {lines[0]} beyond audio")
            first = round(start * rate / 1000)
            stop = min(w.getnframes(), round(end * rate / 1000))
            w.setpos(first)
            left = right = None
            for pos in range(first, stop, hop):
                samples = array("h", w.readframes(min(hop, stop - pos)))
                if sys.byteorder == "big":
                    samples.byteswap()
                if len(samples) != min(hop, stop - pos) * channels:
                    raise ValueError("Truncated WAV")
                if math.sqrt(sum(v * v for v in samples) / len(samples)) >= limit:
                    if left is None:
                        left = round(pos * 1000 / rate)
                    right = round(min(stop, pos + hop) * 1000 / rate)
            previous = rows[-1]["last_ms"] if rows else None
            rows.append(
                dict(
                    cue=int(lines[0]),
                    text=" ".join(lines[2:]),
                    start_ms=start,
                    end_ms=end,
                    gap_ms=start - rows[-1]["end_ms"] if rows else None,
                    first_ms=left,
                    last_ms=right,
                    audible_gap_ms=left - previous
                    if left is not None and previous is not None
                    else None,
                )
            )
    return rows


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("srt", type=Path)
    p.add_argument("wav", type=Path)
    p.add_argument("--db", type=float, default=-40)
    args = p.parse_args()
    try:
        print(
            json.dumps(
                measure(args.srt, args.wav, args.db), ensure_ascii=False, indent=2
            )
        )
    except (OSError, ValueError, EOFError, wave.Error) as error:
        p.error(str(error))

"""Validate a 24 fps bilingual delivery one language at a time."""

from pathlib import Path
import argparse
import json
import subprocess
import re


def frame_clock(timestamps: list[float], frames: int) -> bool:
    """Allow half a Matroska millisecond tick for 24 fps presentation times."""
    return len(timestamps) == frames and all(
        abs(t - i / 24) <= 0.000501 for i, t in enumerate(sorted(timestamps))
    )


def review(path: Path, frames: int, cues: int, width: int = 1920) -> dict:
    streams = json.loads(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-count_packets",
                "-show_streams",
                "-of",
                "json",
                str(path),
            ]
        )
    )["streams"]
    video, audio, sub = streams
    issues = []
    packet_times = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "packet=pts_time",
            "-of",
            "csv=p=0",
            str(path),
        ],
        text=True,
    )
    if not frame_clock(
        [float(line.split(",")[0]) for line in packet_times.splitlines() if line],
        frames,
    ):
        issues.append("video_timing")
    if (
        video["width"],
        video["height"],
        video["avg_frame_rate"],
        int(video["nb_read_packets"]),
    ) != (width, width * 9 // 16, "24/1", frames):
        issues.append("video")
    if (
        audio["codec_name"] != ("pcm_s16le" if path.suffix == ".mkv" else "aac")
        or int(audio["sample_rate"]) != 48000
    ):
        issues.append("audio")
    if sub["codec_type"] != "subtitle":
        issues.append("subtitles")

    def captions(data: str) -> list:
        return [
            block.splitlines()[1:]
            for block in data.strip().replace("\r", "").split("\n\n")
        ]

    text = subprocess.check_output(
        ["ffmpeg", "-v", "error", "-i", str(path), "-map", "0:s:0", "-f", "srt", "-"],
        text=True,
    )
    actual = captions(text)
    if len(actual) != cues or actual != captions(path.with_suffix(".srt").read_text()):
        issues.append("captions")
    last = 0
    for cue in actual:
        start, end = cue[0].split(" --> ")

        def ms(stamp: str) -> int:
            h, m, s, t = map(int, re.split("[:,]", stamp))
            return ((h * 60 + m) * 60 + s) * 1000 + t

        if not last <= ms(start) < ms(end) <= round(frames * 1000 / 24):
            issues.append("cue_time")
        last = ms(end)
    report = subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-nostdin",
            "-xerror",
            "-i",
            str(path),
            "-map",
            "0:a:0",
            "-af",
            "volumedetect",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    samples = int(re.findall(r"n_samples: (\d+)", report.stderr)[-1]) // int(
        audio["channels"]
    )
    peak = float(re.findall(r"max_volume: ([-.0-9]+) dB", report.stderr)[-1])
    if abs(samples - frames * 2000) > 1024 or peak >= 0 or peak < -60:
        issues.append("audio_level_or_duration")
    return dict(
        file=path.name,
        frames=frames,
        cues=len(actual),
        peak_dbfs=peak,
        samples=samples,
        issues=issues,
        passed=not issues,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--frames", type=int, required=True)
    parser.add_argument("--cues", type=int, required=True)
    parser.add_argument("--width", type=int, choices=(640, 1280, 1920), default=1920)
    args = parser.parse_args()
    result = review(args.file, args.frames, args.cues, args.width)
    print(json.dumps(result))
    raise SystemExit(int(not result["passed"]))

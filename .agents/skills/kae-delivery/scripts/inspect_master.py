"""Read-only local master checks. No automatic creative approval."""

import argparse
import hashlib
import json
import subprocess
import sys
from fractions import Fraction
from pathlib import Path


def run(*args: str) -> str:
    return subprocess.run(args, check=True, capture_output=True, text=True).stdout


def inspect(
    path: Path,
    frames: int | None,
    fps: Fraction | None,
    langs: list[str],
    subs: list[str],
    size: str | None,
) -> dict:
    if not path.is_file():
        raise ValueError("Expected a regular local file")
    src = str(path.resolve())
    meta = json.loads(
        run(
            "ffprobe",
            "-v",
            "error",
            "-protocol_whitelist",
            "file",
            "-show_streams",
            "-show_format",
            "-show_chapters",
            "-of",
            "json",
            src,
        )
    )
    streams = meta["streams"]
    videos = [
        s
        for s in streams
        if s["codec_type"] == "video"
        and not s.get("disposition", {}).get("attached_pic")
    ]
    if len(videos) != 1:
        raise ValueError("Expected one video track")
    v = videos[0]
    rate = Fraction(v["avg_frame_rate"])
    if rate <= 0:
        raise ValueError("Unknown frame rate")
    errors = []
    warnings = []

    def check(ok: bool, note: str) -> None:
        if not ok:
            errors.append(note)

    actual_size = f"{v['width']}x{v['height']}"
    check(not size or size == actual_size, "resolution differs")
    check(not fps or rate == fps, "average frame rate differs")
    progress = run(
        "ffmpeg",
        "-nostdin",
        "-v",
        "error",
        "-xerror",
        "-protocol_whitelist",
        "file",
        "-i",
        src,
        "-map",
        f"0:{v['index']}",
        "-map",
        "0:a?",
        "-fps_mode",
        "passthrough",
        "-progress",
        "pipe:1",
        "-nostats",
        "-f",
        "null",
        "-",
    )
    count = int(
        [x.split("=")[1] for x in progress.splitlines() if x.startswith("frame=")][-1]
    )
    check(
        count > 0 and (frames is None or count == frames), "decoded frame count differs"
    )
    if "duration" in v and frames and fps:
        check(
            abs(float(v["duration"]) - float(frames / fps)) < 0.5 / float(fps),
            "video duration differs by half a frame or more",
        )
    tracks = {}
    for kind, expected in [("audio", langs), ("subtitle", subs)]:
        items = [s for s in streams if s["codec_type"] == kind]
        tags = [s.get("tags", {}).get("language", "und") for s in items]
        tracks[kind] = tags
        check(
            not expected or sorted(tags) == sorted(expected), kind + " languages differ"
        )
        if kind == "audio":
            for s in items:
                for key in ["start_time", "duration"]:
                    if key not in v or key not in s:
                        warnings.append(f"Check {key} manually for stream {s['index']}")
                    elif abs(float(s[key]) - float(v[key])) > 1 / float(rate):
                        warnings.append(
                            f"Audio {key} differs over one frame on stream {s['index']}"
                        )
    with path.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    return dict(
        file=path.name,
        sha256=digest,
        decoded_frames=count,
        average_fps=str(rate),
        size=actual_size,
        tracks=tracks,
        chapters=len(meta.get("chapters", [])),
        errors=errors,
        warnings=warnings,
        manual_review_required=True,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("file", type=Path)
    p.add_argument("--frames", type=int)
    p.add_argument("--fps", type=Fraction)
    p.add_argument("--size")
    p.add_argument("--audio", action="append", default=[])
    p.add_argument("--subtitle", action="append", default=[])
    a = p.parse_args()
    try:
        r = inspect(a.file, a.frames, a.fps, a.audio, a.subtitle, a.size)
    except subprocess.CalledProcessError as e:
        p.error(e.stderr[-600:])
    except (OSError, ValueError, KeyError, IndexError, ZeroDivisionError) as e:
        p.error(str(e))
    print(json.dumps(r, indent=2, ensure_ascii=False))
    sys.exit(int(bool(r["errors"])))

"""Encode verified preview frames with the local system FFmpeg."""

import re
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from .blender import RenderError

_FRAME_NAME = re.compile(r"frame-([0-9]+)\.png")


def _frame_count(folder: Path) -> int:
    indices = []
    for frame in folder.glob("frame-*.png"):
        match = _FRAME_NAME.fullmatch(frame.name)
        if not match:
            raise RenderError(f"Invalid frame name: {frame.name}")
        index = int(match.group(1))
        if frame.name != f"frame-{index:04d}.png":
            raise RenderError(f"Invalid frame name: {frame.name}")
        if frame.is_symlink() or not frame.is_file():
            raise RenderError(f"Expected a regular PNG frame file: {frame.name}")
        indices.append(index)
    if not indices:
        raise RenderError("Missing frame: frame-0001.png")
    for expected, index in enumerate(sorted(indices), start=1):
        if index != expected:
            raise RenderError(
                f"Expected frame-{expected:04d}.png, found frame-{index:04d}.png"
            )
    return len(indices)


def _ffmpeg_command(fps: int, frame_count: int, output: Path) -> list[str]:
    return [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-nostdin",
        "-nostats",
        "-n",
        "-xerror",
        "-progress",
        "pipe:1",
        "-protocol_whitelist",
        "file",
        "-f",
        "image2",
        "-pattern_type",
        "sequence",
        "-framerate",
        str(fps),
        "-start_number",
        "1",
        "-start_number_range",
        "1",
        "-c:v",
        "png",
        "-i",
        "frame-%04d.png",
        "-map",
        "0:v:0",
        "-frames:v",
        str(frame_count),
        "-vf",
        "scale=out_color_matrix=bt709:out_range=tv,"
        "setparams=range=tv:colorspace=bt709:color_primaries=bt709:color_trc=bt709",
        "-c:v",
        "libx264",
        "-crf",
        "14",
        "-pix_fmt",
        "yuv420p",
        "-color_primaries",
        "bt709",
        "-color_trc",
        "bt709",
        "-colorspace",
        "bt709",
        "-color_range",
        "tv",
        "-movflags",
        "+faststart",
        str(output),
    ]


def _encoded_all_frames(progress: bytes, expected: int) -> bool:
    """Check the final frame count reported by FFmpeg's progress stream."""
    reports = progress.split(b"progress=")
    if len(reports) < 2 or reports[-1].strip() != b"end":
        return False
    return any(
        key == b"frame" and value.strip() == str(expected).encode("ascii")
        for key, _, value in (line.partition(b"=") for line in reports[-2].splitlines())
    )


def encode(folder: Path, fps: int) -> Path:
    """Publish movie.mp4 only after FFmpeg encodes a contiguous 1-based sequence."""
    if type(fps) is not int or fps < 1:
        raise RenderError("Video frame rate must be a positive integer")
    destination = folder / "movie.mp4"
    try:
        count = _frame_count(folder)
        with TemporaryDirectory(
            dir=folder.absolute(), prefix=".kae-video-"
        ) as temporary:
            staged = Path(temporary) / "movie.mp4"
            try:
                result = subprocess.run(
                    _ffmpeg_command(fps, count, staged),
                    cwd=folder,
                    stdin=subprocess.DEVNULL,
                    capture_output=True,
                )
            except FileNotFoundError as exc:
                if exc.filename == "ffmpeg":
                    raise RenderError(
                        "FFmpeg executable was not found on PATH"
                    ) from exc
                raise
            if result.returncode:
                detail = result.stderr[-1600:].decode("utf-8", errors="replace").strip()
                raise RenderError(f"FFmpeg failed (exit {result.returncode}): {detail}")
            if (
                not _encoded_all_frames(result.stdout, count)
                or not staged.is_file()
                or staged.stat().st_size == 0
            ):
                raise RenderError(
                    f"FFmpeg did not produce a complete {count}-frame MP4"
                )
            staged.replace(destination)
    except OSError as exc:
        raise RenderError(f"Unable to encode MP4: {exc}") from exc
    return destination

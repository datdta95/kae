"""Inspect a local KAE MP4 for common preview defects."""

from fractions import Fraction
from pathlib import Path

from ..backends.blender import RenderError
from ..backends.concat import FPS, MAX_FRAMES, _LOCAL_MP4, _probe, _run

_SAMPLE_WIDTH = 32
_SAMPLE_HEIGHT = 18
_PIXELS = _SAMPLE_WIDTH * _SAMPLE_HEIGHT
_DARK = bytes(value <= 12 for value in range(256))
_LIGHT = bytes(value >= 243 for value in range(256))
_MONOCHROME_PIXELS = (_PIXELS * 99 + 99) // 100


def _kind(pixels: bytes) -> str | None:
    if pixels.translate(_DARK).count(1) >= _MONOCHROME_PIXELS:
        return "black"
    if pixels.translate(_LIGHT).count(1) >= _MONOCHROME_PIXELS:
        return "white"
    return None


def _visual_issues(data: bytes, frames: int, fps: Fraction) -> list[dict]:
    issues = []
    mono_start = 1
    mono_kind = None
    freeze_start = 1
    reference = b""

    def record_mono(end: int) -> None:
        if mono_kind is not None:
            issues.append(dict(code=mono_kind, start_frame=mono_start, end_frame=end))

    def record_freeze(end: int) -> None:
        # A run must have multiple frames and cover at least one second.
        if end > freeze_start and end - freeze_start + 1 >= fps:
            issues.append(dict(code="freeze", start_frame=freeze_start, end_frame=end))

    for frame in range(1, frames + 1):
        start = (frame - 1) * _PIXELS
        pixels = data[start : start + _PIXELS]
        kind = _kind(pixels)
        if kind != mono_kind:
            record_mono(frame - 1)
            mono_kind = kind
            mono_start = frame
        if not reference or (
            pixels != reference
            and sum(abs(a - b) for a, b in zip(pixels, reference)) > _PIXELS
        ):
            record_freeze(frame - 1)
            freeze_start = frame
            reference = pixels
    record_mono(frames)
    record_freeze(frames)
    return sorted(issues, key=lambda issue: (issue["start_frame"], issue["code"]))


def inspect_video(path: Path, expected_frames: int) -> dict:
    """Report decoded frame count, FPS and one-based visual issue intervals."""
    if type(expected_frames) is not int or not 1 <= expected_frames <= MAX_FRAMES:
        raise ValueError(f"Expected frame count must be between 1 and {MAX_FRAMES}")
    if not path.is_file():
        raise RenderError(f"Preview file not found: {path.name}")

    resolved = path.resolve()
    meta = _probe(
        resolved,
        "-select_streams",
        "v:0",
        "-show_entries",
        "stream=width,height,avg_frame_rate",
    )
    try:
        stream = meta["streams"][0]
        width, height = int(stream["width"]), int(stream["height"])
        fps = Fraction(stream["avg_frame_rate"])
        if min(width, height, fps) <= 0:
            raise ValueError
    except (IndexError, KeyError, TypeError, ValueError, ZeroDivisionError) as exc:
        raise RenderError(f"Invalid preview video stream: {path.name}") from exc

    raw = _run(
        [
            "ffmpeg",
            "-hide_banner",
            "-v",
            "error",
            "-nostdin",
            "-xerror",
            *_LOCAL_MP4,
            "-i",
            str(resolved),
            "-map",
            "0:v:0",
            "-an",
            "-filter_threads",
            "1",
            "-vf",
            f"scale={_SAMPLE_WIDTH}:{_SAMPLE_HEIGHT}:flags=area,format=gray",
            "-fps_mode",
            "passthrough",
            "-frames:v",
            str(MAX_FRAMES + 1),
            "-c:v",
            "rawvideo",
            "-threads",
            "1",
            "-f",
            "rawvideo",
            "pipe:1",
        ],
        300,
    )
    frames, remainder = divmod(len(raw), _PIXELS)
    if not frames or remainder:
        raise RenderError(f"Invalid decoded video frames: {path.name}")
    if frames > MAX_FRAMES:
        raise RenderError(f"Preview exceeds {MAX_FRAMES} decoded frames")

    issues = []
    if frames != expected_frames:
        issues.append(dict(code="frame_count", expected=expected_frames, actual=frames))
    if fps != FPS:
        issues.append(dict(code="fps", expected=FPS, actual=float(fps)))
    issues.extend(_visual_issues(raw, frames, fps))
    return dict(
        frames=frames,
        expected_frames=expected_frames,
        fps=float(fps),
        width=width,
        height=height,
        passed=not issues,
        issues=issues,
    )

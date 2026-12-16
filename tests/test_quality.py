from pathlib import Path
from shutil import which
import subprocess

import pytest

from kae.backends.blender import RenderError
from kae.story.quality import inspect_video


def _encode(path: Path, levels: list[int], fps: int = 24) -> None:
    if not which("ffmpeg") or not which("ffprobe"):
        pytest.skip("FFmpeg and ffprobe are required")
    pixels = b"".join(bytes([level]) * (32 * 18 * 3) for level in levels)
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-nostdin",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            "32x18",
            "-framerate",
            str(fps),
            "-i",
            "pipe:0",
            "-c:v",
            "mpeg4",
            "-threads",
            "1",
            str(path),
        ],
        input=pixels,
        capture_output=True,
        timeout=30,
        check=True,
    )


def test_report_good_video(tmp_path: Path) -> None:
    path = tmp_path / "good movie.mp4"
    _encode(path, [40, 100, 60, 90] * 7)
    report = inspect_video(path, 28)
    assert report == dict(
        frames=28,
        expected_frames=28,
        fps=24.0,
        width=32,
        height=18,
        passed=True,
        issues=[],
    )


def test_detects_dark_white_freeze_and_timing(tmp_path: Path) -> None:
    path = tmp_path / "problem video.mp4"
    _encode(path, [0, 0, 255, 255, *([80] * 25), 100, 255], fps=25)
    report = inspect_video(path, 32)
    assert not report["passed"]
    assert report["issues"] == [
        dict(code="frame_count", expected=32, actual=31),
        dict(code="fps", expected=24, actual=25.0),
        dict(code="black", start_frame=1, end_frame=2),
        dict(code="white", start_frame=3, end_frame=4),
        dict(code="freeze", start_frame=5, end_frame=29),
        dict(code="white", start_frame=31, end_frame=31),
    ]


def test_freeze_through_last_frame(tmp_path: Path) -> None:
    path = tmp_path / "freeze.mp4"
    _encode(path, [60, 80, *([100] * 24)])
    assert inspect_video(path, 26)["issues"] == [
        dict(code="freeze", start_frame=3, end_frame=26)
    ]


def test_inspection_rejects_missing_and_corrupt_file(tmp_path: Path) -> None:
    path = tmp_path / "broken.mp4"
    with pytest.raises(RenderError, match="Preview file not found"):
        inspect_video(path, 1)
    if not which("ffprobe"):
        pytest.skip("ffprobe is required")
    path.write_text("not a movie")
    with pytest.raises(RenderError, match="ffprobe failed"):
        inspect_video(path, 1)


@pytest.mark.parametrize("frames", [0, -1, 1.5, True, 1000000])
def test_expected_frame_count_must_be_valid(tmp_path: Path, frames) -> None:
    with pytest.raises(ValueError, match="Expected frame count"):
        inspect_video(tmp_path / "unused.mp4", frames)

"""Offline MP4 concatenation timing, preservation and failure coverage."""

from math import pi, sin
import json
from pathlib import Path
import shutil
import struct
import subprocess
import wave

import pytest

from kae.backends.audio import mux
from kae.backends.blender import RenderError
from kae.backends.concat import concatenate


@pytest.fixture
def ffmpeg() -> None:
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        pytest.skip("FFmpeg integration")
    if b"libx264 " not in _run("ffmpeg", "-hide_banner", "-encoders"):
        pytest.skip("system libx264")


def _run(*command: str) -> bytes:
    return subprocess.run(command, check=True, capture_output=True, timeout=60).stdout


def _video(path: Path, count: int, *, pattern: str = "color=c=blue") -> Path:
    _run(
        "ffmpeg",
        "-v",
        "error",
        "-f",
        "lavfi",
        "-i",
        f"{pattern}{':' if '=' in pattern else '='}size=1920x1080:rate=24",
        "-frames:v",
        str(count),
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-threads",
        "2",
        "-pix_fmt",
        "yuv420p",
        str(path),
    )
    return path


def _tone(path: Path, count: int) -> Path:
    wav = path.with_suffix(".wav")
    samples = [
        round(12_000 * sin(2 * pi * 440 * i / 48_000)) for i in range(count * 2000)
    ]
    with wave.open(str(wav), "wb") as stream:
        stream.setparams((2, 2, 48_000, 0, "NONE", "not compressed"))
        stream.writeframes(
            struct.pack(f"<{len(samples) * 2}h", *(v for s in samples for v in (s, s)))
        )
    mux(path, wav, path)
    return path


def _frame_hashes(path: Path) -> list[bytes]:
    return [
        line.rsplit(b",", 1)[1]
        for line in _run(
            "ffmpeg",
            "-v",
            "error",
            "-i",
            str(path),
            "-map",
            "0:v:0",
            "-f",
            "framemd5",
            "-",
        ).splitlines()
        if not line.startswith(b"#")
    ]


def test_join_copies_b_frame_video_and_pads_missing_audio(
    tmp_path: Path, ffmpeg: None
) -> None:
    short = _video(tmp_path / "one frame.mp4", 1, pattern="color=c=black")
    tone = _tone(_video(tmp_path / "it' s audible.mp4", 9, pattern="testsrc2"), 9)
    quiet = _video(tmp_path / "quiet.mp4", 8)
    output = tmp_path / "complete.mp4"

    assert concatenate([short, tone, quiet, tone], output) == {
        "frames": 27,
        "fps": 24,
        "duration_seconds": 1.125,
        "audio": True,
    }
    streams = json.loads(
        _run("ffprobe", "-v", "error", "-show_streams", "-of", "json", str(output))
    )["streams"]
    video, audio = streams
    assert video["nb_frames"] == "27" and video["start_pts"] == 0
    assert video["duration_ts"] == 27000
    assert audio["codec_name"] == "aac" and audio["channels"] == 2
    assert audio["sample_rate"] == "48000" and audio["duration_ts"] == 54000
    short_hash, tone_hash, quiet_hash = map(_frame_hashes, (short, tone, quiet))
    assert _frame_hashes(output) == short_hash + tone_hash + quiet_hash + tone_hash

    pcm = _run(
        "ffmpeg", "-v", "error", "-i", str(output), "-map", "0:a:0", "-f", "s16le", "-"
    )
    values = struct.unpack(f"<{len(pcm) // 2}h", pcm)

    def mean_absolute(first: int, last: int) -> float:
        block = values[4000 * first : 4000 * last]
        return sum(abs(value) for value in block) / len(block)

    assert mean_absolute(3, 8) > 5000
    assert mean_absolute(12, 16) < 10
    assert mean_absolute(20, 25) > 5000


def test_copy_ten_minutes_from_repeated_short_inputs(
    tmp_path: Path, ffmpeg: None
) -> None:
    source = _video(tmp_path / "short.mp4", 121)
    one_frame = _video(tmp_path / "one.mp4", 1)
    output = tmp_path / "assembly.mp4"
    # 119 fractional-second durations plus one frame sum to exactly 600 s.
    assert concatenate([one_frame, *([source] * 119)], output) == {
        "frames": 14400,
        "fps": 24,
        "duration_seconds": 600.0,
        "audio": False,
    }
    assert output.stat().st_size > source.stat().st_size
    assert not list(tmp_path.glob(".kae-concat-*"))


def test_bad_mp4_keeps_existing_output_and_leaves_no_temporary_files(
    tmp_path: Path, ffmpeg: None
) -> None:
    source = tmp_path / "invalid.mp4"
    source.write_bytes(b"not an MP4")
    output = tmp_path / "complete.mp4"
    output.write_bytes(b"previous episode")

    with pytest.raises(RenderError, match="ffprobe failed"):
        concatenate([source], output)
    assert output.read_bytes() == b"previous episode"
    assert not list(tmp_path.glob(".kae-concat-*"))


def test_final_validation_failure_keeps_existing_output(
    tmp_path: Path, ffmpeg: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    from kae.backends import concat

    source = _video(tmp_path / "clip.mp4", 3)
    output = tmp_path / "complete.mp4"
    output.write_bytes(b"previous episode")
    inspect = concat._inspect

    def fail_final(path: Path, *, joined: bool = False) -> concat._Clip:
        result = inspect(path, joined=joined)
        if joined:
            raise RenderError("simulated synchronization failure")
        return result

    monkeypatch.setattr(concat, "_inspect", fail_final)
    with pytest.raises(RenderError, match="simulated synchronization failure"):
        concatenate([source], output)
    assert output.read_bytes() == b"previous episode"
    assert not list(tmp_path.glob(".kae-concat-*"))


def test_rejects_symlinks_and_empty_inputs(tmp_path: Path) -> None:
    file = tmp_path / "movie.mp4"
    file.touch()
    link = tmp_path / "linked.mp4"
    link.symlink_to(file)
    output = tmp_path / "complete.mp4"
    with pytest.raises(RenderError, match="regular MP4"):
        concatenate([link], output)
    with pytest.raises(RenderError, match="completed MP4 inputs"):
        concatenate([], output)
    assert not output.exists()


def test_aac_gap_with_correct_total_duration_is_rejected(
    tmp_path: Path, ffmpeg: None
) -> None:
    source = _tone(_video(tmp_path / "tone.mp4", 24), 24)
    bad = tmp_path / "gap.mp4"
    _run(
        "ffmpeg",
        "-v",
        "error",
        "-i",
        str(source),
        "-map",
        "0:v",
        "-map",
        "0:a",
        "-c:v",
        "copy",
        "-af",
        "atrim=duration=1,aselect='not(between(t,0.2,0.5))'",
        "-c:a",
        "aac",
        "-movie_timescale",
        "48000",
        str(bad),
    )
    stream = json.loads(
        _run(
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "a:0",
            "-show_streams",
            "-of",
            "json",
            str(bad),
        )
    )["streams"][0]
    assert stream["duration_ts"] == 48000 and stream["start_pts"] == 0
    output = tmp_path / "finished.mp4"
    output.write_bytes(b"previous")
    with pytest.raises(RenderError, match="discontinuous AAC"):
        concatenate([bad], output)
    assert output.read_bytes() == b"previous"

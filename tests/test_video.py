import errno
import json
import shutil
import struct
import subprocess
import zlib
from pathlib import Path

import pytest

from kae.backends import video
from kae.backends.blender import RenderError


@pytest.fixture
def sequence(tmp_path: Path) -> Path:
    for number in (1, 2):
        (tmp_path / f"frame-{number:04d}.png").write_bytes(b"test frame")
    return tmp_path


@pytest.mark.parametrize(
    ("names", "message"),
    [
        ([], "Missing frame: frame-0001.png"),
        (["frame-0000.png", "frame-0001.png"], "found frame-0000.png"),
        (["frame-0002.png"], "found frame-0002.png"),
        (["frame-0001.png", "frame-0003.png"], "Expected frame-0002.png"),
        (["frame-1.png"], "Invalid frame name"),
        (["frame-test.png"], "Invalid frame name"),
    ],
)
def test_rejects_invalid_sequences_before_ffmpeg(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, names: list[str], message: str
) -> None:
    for name in names:
        (tmp_path / name).touch()

    def unexpected_call(*args: object, **kwargs: object) -> None:
        pytest.fail(
            "A malformed frame sequence must be rejected before invoking FFmpeg"
        )

    monkeypatch.setattr(video.subprocess, "run", unexpected_call)
    with pytest.raises(RenderError, match=message):
        video.encode(tmp_path, 24)


def test_symlink_frame_is_rejected(sequence: Path) -> None:
    (sequence / "frame-0003.png").symlink_to(sequence / "frame-0001.png")
    with pytest.raises(RenderError, match="regular PNG frame file"):
        video.encode(sequence, 24)


@pytest.mark.parametrize("fps", [0, -1, False, 24.0])
def test_invalid_frame_rates_are_rejected(sequence: Path, fps: int) -> None:
    with pytest.raises(RenderError, match="positive integer"):
        video.encode(sequence, fps)


@pytest.mark.parametrize(
    ("returncode", "progress", "message"),
    [
        (7, b"", "FFmpeg failed.*unsupported codec"),
        (0, b"frame=1\nprogress=end\n", "complete 2-frame MP4"),
        (0, b"frame=2\nprogress=continue\n", "complete 2-frame MP4"),
    ],
)
def test_encoder_failure_cleans_up_and_preserves_prior_movie(
    sequence: Path,
    monkeypatch: pytest.MonkeyPatch,
    returncode: int,
    progress: bytes,
    message: str,
) -> None:
    movie = sequence / "movie.mp4"
    movie.write_bytes(b"prior valid export")

    def failed(
        command: list[str], **kwargs: object
    ) -> subprocess.CompletedProcess[bytes]:
        assert kwargs["cwd"] == sequence
        output = Path(command[-1])
        assert output != movie and output.parent.parent == sequence
        output.write_bytes(b"partial movie")
        return subprocess.CompletedProcess(
            command, returncode, progress, b"unsupported codec"
        )

    monkeypatch.setattr(video.subprocess, "run", failed)
    with pytest.raises(RenderError, match=message):
        video.encode(sequence, 24)
    assert movie.read_bytes() == b"prior valid export"
    assert {item.name for item in sequence.iterdir()} == {
        "frame-0001.png",
        "frame-0002.png",
        "movie.mp4",
    }


def test_missing_binary_is_reported(
    sequence: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def missing(*args: object, **kwargs: object) -> None:
        raise FileNotFoundError(errno.ENOENT, "No such file", "ffmpeg")

    monkeypatch.setattr(video.subprocess, "run", missing)
    with pytest.raises(RenderError, match="FFmpeg executable was not found"):
        video.encode(sequence, 24)
    assert not (sequence / "movie.mp4").exists()
    assert not list(sequence.glob(".kae-video-*"))


def _write_png(path: Path, color: bytes) -> None:
    width, height = 32, 16

    def chunk(kind: bytes, data: bytes) -> bytes:
        payload = kind + data
        return (
            struct.pack(">I", len(data))
            + payload
            + struct.pack(">I", zlib.crc32(payload))
        )

    path.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress((b"\x00" + color * width) * height))
        + chunk(b"IEND", b"")
    )


def test_real_local_encode_has_expected_stream_and_faststart(tmp_path: Path) -> None:
    for executable in ("ffmpeg", "ffprobe"):
        if shutil.which(executable) is None:
            pytest.skip(f"{executable} is not installed")
    codecs = subprocess.run(
        ["ffmpeg", "-hide_banner", "-encoders"], capture_output=True, check=True
    )
    if b"libx264 " not in codecs.stdout:
        pytest.skip("system FFmpeg lacks libx264")

    folder = tmp_path / "frames 100% local"
    folder.mkdir()
    _write_png(folder / "frame-0001.png", b"\x10\x80\xff")
    _write_png(folder / "frame-0002.png", b"\x80\xff\x10")
    destination = folder / "movie.mp4"
    destination.write_bytes(b"prior export")
    assert video.encode(folder, 24) == destination

    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(destination)],
        capture_output=True,
        check=True,
    )
    (stream,) = json.loads(probe.stdout)["streams"]
    assert stream["codec_name"] == "h264"
    assert [stream["width"], stream["height"]] == [32, 16]
    assert stream["pix_fmt"] == "yuv420p"
    assert stream["avg_frame_rate"] == "24/1"
    assert stream["nb_frames"] == "2"
    assert (
        stream["color_space"]
        == stream["color_transfer"]
        == stream["color_primaries"]
        == "bt709"
    )
    assert stream["color_range"] == "tv"
    data = destination.read_bytes()
    assert data.index(b"moov") < data.index(b"mdat")

"""Audio timing, mixing, confinement and real local mux coverage."""

from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import wave

import pytest

from kae.backends.audio import mix, mux
from kae.backends.blender import RenderError


def _wav(
    path: Path,
    samples: list[int],
    *,
    rate: int = 48_000,
    channels: int = 1,
    width: int = 2,
) -> Path:
    with wave.open(str(path), "wb") as output:
        output.setparams((channels, width, rate, 0, "NONE", "not compressed"))
        output.writeframes(
            b"".join(
                value.to_bytes(width, "little", signed=width != 1) for value in samples
            )
        )
    return path


def _read(path: Path, frames: int) -> tuple[int, ...]:
    with wave.open(str(path), "rb") as wav:
        assert wav.getparams()[:4] == (2, 2, 48_000, frames * 2_000)
        return struct.unpack(f"<{frames * 4_000}h", wav.readframes(wav.getnframes()))


def test_exact_length_offset_digest_and_repeated_mix(tmp_path: Path) -> None:
    source = _wav(tmp_path / "voice.wav", [1000, -2000])
    first, second = tmp_path / "first", tmp_path / "second"
    first.mkdir()
    second.mkdir()
    cue = {"file": "voice.wav", "start_frame": 2, "gain": 0.5, "loop": False}
    wav = mix(tmp_path, [cue | {"sha256": None}], 3, first)
    assert wav == first / "audio.wav"
    verified = mix(
        tmp_path, [cue | {"sha256": sha256(source.read_bytes()).hexdigest()}], 3, second
    )
    assert wav.read_bytes() == verified.read_bytes()
    samples = _read(wav, 3)
    assert set(samples[:4_000]) == {0}
    assert samples[4_000:4_004] == (500, 500, -1000, -1000)
    assert set(samples[4_004:]) == {0}


def test_silence_and_resampled_loop(tmp_path: Path) -> None:
    assert set(_read(mix(tmp_path, [], 1, tmp_path), 1)) == {0}
    _wav(tmp_path / "sample.wav", [0, 10000], rate=24_000)
    once = _read(mix(tmp_path, [{"file": "sample.wav"}], 1, tmp_path), 1)[::2]
    assert once[:5] == (0, 5000, 10000, 10000, 0)
    loop = _read(mix(tmp_path, [{"file": "sample.wav", "loop": True}], 1, tmp_path), 1)[
        ::2
    ]
    assert loop[:8] == (0, 5000, 10000, 5000) * 2
    assert loop[-4:] == loop[:4]


@pytest.mark.parametrize(
    ("width", "input_value"),
    [(1, 192), (2, 16_384), (3, 4_194_304), (4, 1_073_741_824)],
)
def test_supported_pcm_integer_widths(
    tmp_path: Path, width: int, input_value: int
) -> None:
    _wav(tmp_path / "voice.wav", [input_value], width=width)
    assert _read(mix(tmp_path, [{"file": "voice.wav"}], 1, tmp_path), 1)[:2] == (
        16384,
        16384,
    )


def test_overloaded_mix_attenuates_without_flattening_peaks(tmp_path: Path) -> None:
    _wav(tmp_path / "stereo.wav", [20_000, 10_000, -20_000, -5000], channels=2)
    cue = {"file": "stereo.wav", "gain": 2}
    wav = mix(tmp_path, [cue, cue], 1, tmp_path)
    assert _read(wav, 1)[:4] == (32767, 16384, -32767, -8192)


def test_stem_reuses_source_and_ignores_program_gain(
    tmp_path: Path, monkeypatch
) -> None:
    from kae.backends import audio

    _wav(tmp_path / "speech.wav", [400, -800])
    _wav(tmp_path / "music.wav", [100])
    stem = tmp_path / "speech"
    stem.mkdir()
    reads = []
    read = audio._read_source

    def track_read(root: Path, file: str) -> bytes:
        reads.append(file)
        return read(root, file)

    monkeypatch.setattr(audio, "_read_source", track_read)
    output = mix(
        tmp_path,
        [
            {"file": "music.wav", "loop": True},
            {"file": "speech.wav", "start_frame": 2, "gain": 0, "loop": True},
        ],
        2,
        tmp_path,
        stems={1: stem},
    )
    assert reads == ["music.wav", "speech.wav"]
    assert set(_read(output, 2)) == {100}
    speech = _read(stem / "audio.wav", 2)
    assert set(speech[:4000]) == {0}
    assert speech[4000:4008] == (400, 400, -800, -800) * 2


def test_bad_stem_configuration_does_not_publish_outputs(tmp_path: Path) -> None:
    _wav(tmp_path / "voice.wav", [0])
    cues = [{"file": "voice.wav"}]
    for stems in ({1: tmp_path}, {0: tmp_path}, {False: tmp_path}):
        with pytest.raises(RenderError):
            mix(tmp_path, cues, 1, tmp_path, stems=stems)
    assert not (tmp_path / "audio.wav").exists()


@pytest.mark.parametrize(
    "alteration",
    [
        {"file": "/tmp/voice.wav"},
        {"file": "../voice.wav"},
        {"file": "sound\\voice.wav"},
        {"start_frame": 0},
        {"start_frame": 2},
        {"gain": True},
        {"gain": -1},
        {"gain": float("inf")},
        {"gain": float("nan")},
        {"loop": 1},
        {"sha256": "malformed"},
        {"sha256": "0" * 64},
    ],
)
def test_rejects_invalid_cues_and_preserves_previous_wav(
    tmp_path: Path, alteration: dict
) -> None:
    _wav(tmp_path / "voice.wav", [1])
    old = mix(tmp_path, [], 1, tmp_path)
    original = old.read_bytes()
    with pytest.raises(RenderError):
        mix(tmp_path, [{"file": "voice.wav"} | alteration], 1, tmp_path)
    assert original == old.read_bytes()
    assert not list(tmp_path.glob(".kae-audio-*"))


def test_source_must_be_regular_and_cannot_use_symlinks(tmp_path: Path) -> None:
    target = _wav(tmp_path / "real.wav", [0])
    (tmp_path / "linked.wav").symlink_to(target)
    (tmp_path / "alias").symlink_to(tmp_path, target_is_directory=True)
    (tmp_path / "dir.wav").mkdir()
    os.mkfifo(tmp_path / "fifo.wav")
    for file in ("linked.wav", "alias/real.wav", "dir.wav", "fifo.wav", "missing.wav"):
        with pytest.raises(RenderError):
            mix(tmp_path, [{"file": file}], 1, tmp_path)
    assert not (tmp_path / "audio.wav").exists()


def test_rejects_truncated_or_unsupported_wav_and_limits(tmp_path: Path) -> None:
    path = _wav(tmp_path / "truncated.wav", [300, -100])
    path.write_bytes(path.read_bytes()[:-1])
    with pytest.raises(RenderError, match="Truncated"):
        mix(tmp_path, [{"file": path.name}], 1, tmp_path)
    _wav(tmp_path / "rates.wav", [1], rate=192_000)
    with pytest.raises(RenderError, match="8–96 kHz"):
        mix(tmp_path, [{"file": "rates.wav"}], 1, tmp_path)
    with pytest.raises(RenderError, match="480"):
        mix(tmp_path, [], 481, tmp_path)
    with pytest.raises(RenderError, match="32 cues"):
        mix(tmp_path, [{"file": "test.wav"}] * 33, 1, tmp_path)


def _run(*command: str) -> bytes:
    return subprocess.run(command, check=True, capture_output=True, timeout=30).stdout


@pytest.mark.skipif(
    not shutil.which("ffmpeg") or not shutil.which("ffprobe"),
    reason="FFmpeg integration",
)
def test_live_mux_preserves_video_packets_and_adds_aac_in_place(tmp_path: Path) -> None:
    if b"libx264 " not in _run("ffmpeg", "-hide_banner", "-encoders"):
        pytest.skip("system FFmpeg lacks libx264")
    movie = tmp_path / "clip.mp4"
    _run(
        "ffmpeg",
        "-v",
        "error",
        "-f",
        "lavfi",
        "-i",
        "color=c=blue:s=32x16:r=24",
        "-frames:v",
        "6",
        "-c:v",
        "libx264",
        str(movie),
    )
    _wav(tmp_path / "voice.wav", [4000, -4000])
    wav = mix(tmp_path, [{"file": "voice.wav", "loop": True}], 6, tmp_path)
    hashes = (
        "ffprobe",
        "-v",
        "error",
        "-select_streams",
        "v:0",
        "-show_packets",
        "-show_entries",
        "packet=data_hash",
        "-show_data_hash",
        "sha256",
        "-of",
        "json",
    )
    before = _run(*hashes, str(movie))
    mux(movie, wav, movie)
    assert before == _run(*hashes, str(movie))
    video, audio = json.loads(
        _run("ffprobe", "-v", "error", "-show_streams", "-of", "json", str(movie))
    )["streams"]
    assert video["codec_name"] == "h264" and video["nb_frames"] == "6"
    assert audio["codec_name"] == "aac" and audio["channels"] == 2
    assert audio["sample_rate"] == "48000" and audio["duration_ts"] == 12_000
    contents = movie.read_bytes()
    assert contents.index(b"moov") < contents.index(b"mdat")


def test_mux_failure_preserves_prior_mp4(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from kae.backends import audio

    movie = tmp_path / "clip.mp4"
    movie.write_bytes(b"prior MP4")
    wav = mix(tmp_path, [], 1, tmp_path)

    def failure(
        command: list[str], **kwargs: object
    ) -> subprocess.CompletedProcess[bytes]:
        Path(command[-1]).write_bytes(b"incomplete")
        return subprocess.CompletedProcess(command, 1, b"", b"mux failed")

    monkeypatch.setattr(audio.subprocess, "run", failure)
    with pytest.raises(RenderError, match="mux failed"):
        mux(movie, wav, movie)
    assert movie.read_bytes() == b"prior MP4"
    assert not list(tmp_path.glob(".kae-mux-*"))


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="FFmpeg resampling")
@pytest.mark.parametrize("frequency", [1000, 40000])
def test_high_rate_filter(tmp_path, frequency):
    from math import sin, tau

    samples = [round(16000 * sin(tau * frequency * i / 96000)) for i in range(4000)]
    _wav(tmp_path / "hi.wav", samples, rate=96000)
    result = _read(mix(tmp_path, [{"file": "hi.wav"}], 2, tmp_path), 2)
    peak = max(map(abs, result[256:3800:2]))
    if frequency == 1000:
        assert 15900 < peak < 16100
    else:
        assert peak < 10
    assert not any(result[4000:])

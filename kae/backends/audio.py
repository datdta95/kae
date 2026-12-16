"""Deterministic local PCM mixing and FFmpeg muxing for short previews."""

from array import array
from collections.abc import Callable
from contextlib import ExitStack
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
import os
from pathlib import Path
import re
from stat import S_ISREG
import subprocess
import sys
from tempfile import TemporaryDirectory
import wave

from .blender import RenderError

RATE = 48_000
SAMPLES_PER_FRAME = 2_000
MAX_FRAMES = 480
MAX_CUES = 32
MAX_SOURCE_BYTES = 64 * 1024 * 1024
MAX_SOURCE_SECONDS = 120


@dataclass(frozen=True)
class _Cue:
    file: str
    start: int
    gain: float
    loop: bool
    digest: str | None

    @classmethod
    def load(cls, data: dict, frames: int) -> "_Cue":
        if not isinstance(data, dict) or data.keys() - {
            "file",
            "start_frame",
            "gain",
            "loop",
            "sha256",
        }:
            raise RenderError("Invalid audio cue fields")
        file = data.get("file")
        start = data.get("start_frame", 1)
        gain = data.get("gain", 1.0)
        loop = data.get("loop", False)
        digest = data.get("sha256")
        if not isinstance(file, str) or not file:
            raise RenderError("Audio cue needs a workspace-relative WAV file")
        if type(start) is not int or not 1 <= start <= frames:
            raise RenderError(f"Audio cue start_frame must be in 1..{frames}")
        if type(gain) not in (int, float) or not 0 <= gain <= 4:
            raise RenderError("Audio cue gain must be in [0, 4]")
        if type(loop) is not bool:
            raise RenderError("Audio cue loop must be boolean")
        if digest is not None and (
            not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest)
        ):
            raise RenderError("Audio cue SHA-256 must be lowercase hexadecimal or null")
        return cls(file, start, gain, loop, digest)


def _read_source(root: Path, file: str) -> bytes:
    relative = Path(file)
    if (
        relative.is_absolute()
        or ".." in relative.parts
        or "\\" in file
        or "\0" in file
        or relative.suffix.lower() != ".wav"
    ):
        raise RenderError("Expected a workspace-relative WAV file")

    # Traverse each component relative to an open directory and never follow
    # symlinks, including when entries are exchanged during validation.
    directory_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    try:
        directory = os.open(root, directory_flags)
        try:
            for part in relative.parts[:-1]:
                child = os.open(part, directory_flags, dir_fd=directory)
                os.close(directory)
                directory = child
            descriptor = os.open(
                relative.name,
                os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                dir_fd=directory,
            )
        finally:
            os.close(directory)
        try:
            info = os.fstat(descriptor)
            if not S_ISREG(info.st_mode) or info.st_size > MAX_SOURCE_BYTES:
                raise RenderError(f"Expected a regular WAV file up to 64 MiB: {file}")
            with os.fdopen(descriptor, "rb", closefd=False) as stream:
                data = stream.read(MAX_SOURCE_BYTES + 1)
            if len(data) > MAX_SOURCE_BYTES:
                raise RenderError(f"WAV file exceeds 64 MiB: {file}")
            return data
        finally:
            os.close(descriptor)
    except OSError as exc:
        raise RenderError(
            f"Unable to open local WAV file {file}: {exc.strerror}"
        ) from exc


@dataclass(frozen=True)
class _PCM:
    samples: array
    channels: int
    rate: int
    frames: int
    multiplier: float


def _downsample(raw: bytes, channels: int, width: int, rate: int, frames: int) -> _PCM:
    """Band-limit high-rate PCM before decimation. Feed only decoded samples."""
    endian = "le" if sys.byteorder == "little" else "be"
    fmt = "u8" if width == 1 else f"s{8 * width}{endian}"
    # No project can use more than 20 seconds. Keep extra input for the
    # filter tail, including silence for sources shorter than the kernel.
    duration = min(frames, rate * MAX_FRAMES // 24)
    count = (duration * RATE + rate - 1) // rate
    stride = channels * width
    padding = (b"\x80" if width == 1 else b"\0") * (128 * stride)
    try:
        result = subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-nostdin",
                "-protocol_whitelist",
                "pipe",
                "-f",
                fmt,
                "-ar",
                str(rate),
                "-ac",
                str(channels),
                "-i",
                "pipe:0",
                "-af",
                f"aresample={RATE}:filter_size=64",
                "-f",
                f"f32{endian}",
                "pipe:1",
            ],
            input=raw[: (duration + 128) * stride] + padding,
            capture_output=True,
            timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RenderError("WAV above 48 kHz needs local FFmpeg resampling") from exc
    if result.returncode or len(result.stdout) < count * channels * 4:
        raise RenderError("Incomplete high-rate WAV resampling")
    samples = array("f", result.stdout[: count * channels * 4])
    return _PCM(samples, channels, RATE, count, 32768.0)


def _decode(data: bytes, file: str, *, resample_high_rate: bool = True) -> _PCM:
    try:
        with wave.open(BytesIO(data), "rb") as wav:
            channels, width, rate, frames, compression, _ = wav.getparams()
            if (
                channels not in (1, 2)
                or width not in (1, 2, 3, 4)
                or not 8_000 <= rate <= 96_000
                or compression != "NONE"
                or not 1 <= frames <= MAX_SOURCE_SECONDS * rate
            ):
                raise RenderError(
                    f"Expected 8–96 kHz mono or stereo PCM WAV, up to 120 seconds: {file}"
                )
            raw = wav.readframes(frames + 1)
            if len(raw) != frames * channels * width:
                raise RenderError(f"Truncated or misaligned PCM samples: {file}")
    except (wave.Error, EOFError) as exc:
        raise RenderError(f"Invalid PCM WAV file {file}: {exc}") from exc

    if rate > RATE and resample_high_rate:
        return _downsample(raw, channels, width, rate, frames)
    if width == 1:
        samples = array("h", (value - 128 for value in raw))
    elif width == 3:
        samples = array(
            "i",
            (
                int.from_bytes(raw[offset : offset + 3], sys.byteorder, signed=True)
                for offset in range(0, len(raw), 3)
            ),
        )
    else:
        samples = array("h" if width == 2 else "i")
        samples.frombytes(raw)
    return _PCM(samples, channels, rate, frames, 2.0 ** (16 - 8 * width))


def _add(mixed: array, cue: _Cue, pcm: _PCM, stem: array | None) -> None:
    start = (cue.start - 1) * SAMPLES_PER_FRAME
    count = len(mixed) // 2 - start
    if not cue.loop:
        count = min(count, (pcm.frames * RATE + pcm.rate - 1) // pcm.rate)
    channels = pcm.channels
    samples = pcm.samples
    for step in range(count):
        first, remainder = divmod(step * pcm.rate, RATE)
        first %= pcm.frames
        second = first + 1
        if second == pcm.frames:
            second = 0 if cue.loop else first
        index = 2 * (start + step)
        left, right = first * channels, second * channels
        t = remainder / RATE
        first_channel = (
            samples[left] + (samples[right] - samples[left]) * t
        ) * pcm.multiplier
        if channels == 1:
            second_channel = first_channel
        else:
            second_channel = (
                samples[left + 1] + (samples[right + 1] - samples[left + 1]) * t
            ) * pcm.multiplier
        mixed[index] += first_channel * cue.gain
        mixed[index + 1] += second_channel * cue.gain
        if stem is not None:
            stem[index] = first_channel
            stem[index + 1] = second_channel


def _encode_pcm(mixed: array) -> bytes:
    # Attenuate the whole mix only when necessary, preserving relative levels
    # and avoiding clipping or sample-by-sample limiting.
    high, low = max(mixed), min(mixed)
    scale = min(1.0, 32767 / max(32767, high), 32768 / max(32768, -low))
    samples = array("h", (round(value * scale) for value in mixed))
    return samples.tobytes()


def _stage_wav(
    stack: ExitStack, folder: Path, samples: array, frames: int
) -> tuple[Path, Path]:
    temporary = stack.enter_context(
        TemporaryDirectory(dir=folder.absolute(), prefix=".kae-audio-")
    )
    staged = Path(temporary) / "audio.wav"
    with wave.open(str(staged), "wb") as wav:
        wav.setparams(
            (2, 2, RATE, frames * SAMPLES_PER_FRAME, "NONE", "not compressed")
        )
        wav.writeframes(_encode_pcm(samples))
    return staged, folder / "audio.wav"


def mix(
    root: Path,
    cues: list[dict],
    frames: int,
    folder: Path,
    *,
    stems: dict[int, Path] | None = None,
    capture: Callable[[int, bytes], None] | None = None,
) -> Path:
    """Write a 24 fps preview mix and optional unit-gain isolated cue WAVs."""
    if type(frames) is not int or not 1 <= frames <= MAX_FRAMES:
        raise RenderError("Audio mix must cover 1–480 video frames at 24 fps")
    if not isinstance(cues, list) or len(cues) > MAX_CUES:
        raise RenderError("Audio mix supports at most 32 cues")
    stems = {} if stems is None else stems
    if not isinstance(stems, dict) or any(
        type(index) is not int
        or not 0 <= index < len(cues)
        or not isinstance(path, Path)
        for index, path in stems.items()
    ):
        raise RenderError(
            "Audio stems require zero-based cue indices and output directories"
        )
    validated = [_Cue.load(cue, frames) for cue in cues]
    mixed = array("d", [0.0]) * (2 * frames * SAMPLES_PER_FRAME)
    try:
        if len({p.resolve() for p in (folder, *stems.values())}) != 1 + len(stems):
            raise RenderError("Audio mix and stems require distinct output directories")
        with ExitStack() as stack:
            outputs = []
            for index, cue in enumerate(validated):
                data = _read_source(root, cue.file)
                if cue.digest is not None and sha256(data).hexdigest() != cue.digest:
                    raise RenderError(f"WAV SHA-256 mismatch: {cue.file}")
                pcm = _decode(data, cue.file)
                if capture is not None:
                    capture(index, data)
                stem = array("d", [0.0]) * len(mixed) if index in stems else None
                if cue.gain or stem is not None:
                    _add(mixed, cue, pcm, stem)
                if stem is not None:
                    outputs.append(_stage_wav(stack, stems[index], stem, frames))
            main = _stage_wav(stack, folder, mixed, frames)
            for staged, destination in (*outputs, main):
                staged.replace(destination)
    except (OSError, wave.Error) as exc:
        raise RenderError(f"Unable to write preview WAV: {exc}") from exc
    return main[1]


def mux(movie: Path, wav: Path, output: Path) -> None:
    """Copy a local MP4's video stream and attach a stereo AAC preview track."""
    try:
        if any(path.is_symlink() or not path.is_file() for path in (movie, wav)):
            raise RenderError("Muxing needs a local regular MP4 and WAV file")
        with TemporaryDirectory(
            dir=output.parent.absolute(), prefix=".kae-mux-"
        ) as temporary:
            staged = Path(temporary) / "movie.mp4"
            command = [
                "ffmpeg",
                "-hide_banner",
                "-loglevel",
                "error",
                "-nostdin",
                "-n",
                "-xerror",
                "-abort_on",
                "empty_output_stream",
                "-protocol_whitelist",
                "file",
                "-f",
                "mov",
                "-enable_drefs",
                "0",
                "-i",
                str(movie.absolute()),
                "-protocol_whitelist",
                "file",
                "-f",
                "wav",
                "-i",
                str(wav.absolute()),
                "-map",
                "0:v:0",
                "-map",
                "1:a:0",
                "-map_metadata",
                "-1",
                "-map_chapters",
                "-1",
                "-c:v",
                "copy",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "-ar",
                str(RATE),
                "-ac",
                "2",
                "-movflags",
                "+faststart",
                "-f",
                "mp4",
                str(staged),
            ]
            try:
                result = subprocess.run(
                    command, stdin=subprocess.DEVNULL, capture_output=True, timeout=120
                )
            except FileNotFoundError as exc:
                raise RenderError("FFmpeg executable was not found on PATH") from exc
            except subprocess.TimeoutExpired as exc:
                raise RenderError("FFmpeg audio mux timed out") from exc
            if result.returncode:
                detail = result.stderr[-1600:].decode("utf-8", errors="replace").strip()
                raise RenderError(
                    f"FFmpeg audio mux failed (exit {result.returncode}): {detail}"
                )
            if not staged.is_file() or not staged.stat().st_size:
                raise RenderError("FFmpeg did not produce a complete MP4")
            staged.replace(output)
    except OSError as exc:
        raise RenderError(f"Unable to mux preview audio: {exc}") from exc

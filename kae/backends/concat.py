"""Join completed KAE previews without re-encoding video."""

from dataclasses import dataclass
from fractions import Fraction
import json
from pathlib import Path
from shutil import copyfileobj
import subprocess
from tempfile import TemporaryDirectory

from .audio import RATE, SAMPLES_PER_FRAME
from .blender import RenderError

FPS = 24
MAX_CLIPS = 240
MAX_FRAMES = 30 * 60 * FPS
_VIDEO_STEP = 1000
_VIDEO_CLOCK = FPS * _VIDEO_STEP
_PCM_BYTES_PER_SAMPLE_FRAME = 4
_LOCAL_MP4 = ("-protocol_whitelist", "file", "-f", "mov", "-enable_drefs", "0")
_FFMPEG = (
    "ffmpeg",
    "-hide_banner",
    "-loglevel",
    "error",
    "-nostdin",
    "-n",
    "-xerror",
    "-abort_on",
    "empty_output_stream",
)
_PROBE_TIMEOUT = 300
_FFMPEG_TIMEOUT = 300


@dataclass(frozen=True)
class _Clip:
    path: Path
    frames: int
    audio: bool
    reorder_delay: int


def _run(command: list[str], timeout: int, cwd: Path | None = None) -> bytes:
    try:
        result = subprocess.run(
            command,
            cwd=cwd,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=timeout,
        )
    except FileNotFoundError as exc:
        raise RenderError(f"{command[0]} executable was not found on PATH") from exc
    except subprocess.TimeoutExpired as exc:
        raise RenderError(f"{command[0]} timed out during MP4 concatenation") from exc
    if result.returncode:
        detail = result.stderr[-1600:].decode("utf-8", errors="replace").strip()
        raise RenderError(f"{command[0]} failed (exit {result.returncode}): {detail}")
    return result.stdout


def _probe(path: Path, *args: str) -> dict:
    data = _run(
        ["ffprobe", "-v", "error", *_LOCAL_MP4, *args, "-of", "json", str(path)],
        _PROBE_TIMEOUT,
    )
    try:
        return json.loads(data)
    except (UnicodeError, ValueError) as exc:
        raise RenderError(f"Invalid ffprobe output for {path.name}") from exc


def _video_timing(path: Path, frames: int, clock: Fraction, *, joined: bool) -> int:
    """Verify one frame on each 24 fps timestamp and return H.264 reorder delay."""
    data = _probe(
        path, "-select_streams", "v:0", "-show_entries", "packet=pts,dts,duration,flags"
    )
    try:
        step = Fraction(1, FPS) / clock
        if step.denominator != 1:
            raise ValueError
        packets = data["packets"]
        if len(packets) != frames or "K" not in packets[0]["flags"]:
            raise ValueError
        pts = [int(packet["pts"]) for packet in packets]
        dts = [int(packet["dts"]) for packet in packets]
        if (
            sorted(pts) != list(range(0, frames * int(step), int(step)))
            or any(int(p["duration"]) != step for p in packets)
            or any(left >= right for left, right in zip(dts, dts[1:]))
            or any(decode > present for decode, present in zip(dts, pts, strict=True))
            or (
                joined
                and any(right - left != step for left, right in zip(dts, dts[1:]))
            )
        ):
            raise ValueError
        return max(i - pts_frame // int(step) for i, pts_frame in enumerate(pts))
    except (IndexError, KeyError, TypeError, ValueError, ZeroDivisionError) as exc:
        raise RenderError(
            f"Invalid or discontinuous 24 fps video timestamps: {path.name}"
        ) from exc


def _audio_timing(path: Path, stream: dict) -> None:
    """KAE encodes 1024-sample AAC packets with a possibly trimmed final packet."""
    data = _run(
        [
            "ffprobe",
            "-v",
            "error",
            *_LOCAL_MP4,
            "-select_streams",
            "a:0",
            "-show_entries",
            "packet=pts,duration",
            "-of",
            "csv=p=0",
            str(path),
        ],
        _PROBE_TIMEOUT,
    )
    try:
        if Fraction(stream["time_base"]) != Fraction(1, RATE):
            raise ValueError
        end = int(stream["duration_ts"])
        expected = None
        for line in data.splitlines():
            if not line.strip():
                continue
            pts, duration = map(int, line.split(b",", 2)[:2])
            if expected is None:
                # FFmpeg normally emits a leading encoder-delay packet.
                if pts not in (-1024, 0):
                    raise ValueError
            elif pts != expected:
                raise ValueError
            if duration != min(1024, end - pts) or duration <= 0:
                raise ValueError
            expected = pts + duration
        if expected != end:
            raise ValueError
    except (KeyError, TypeError, ValueError, ZeroDivisionError) as exc:
        raise RenderError(
            f"Invalid or discontinuous AAC timestamps: {path.name}"
        ) from exc


def _inspect(path: Path, *, joined: bool = False) -> _Clip:
    data = _probe(
        path,
        "-show_entries",
        "stream=codec_type,codec_name,width,height,pix_fmt,r_frame_rate,avg_frame_rate,"
        "start_pts,duration_ts,time_base,nb_frames,sample_rate,channels",
    )
    try:
        streams = data["streams"]
        video = next(s for s in streams if s["codec_type"] == "video")
        audio = next((s for s in streams if s["codec_type"] == "audio"), None)
        frames = int(video["nb_frames"])
        clock = Fraction(video["time_base"])
        duration = Fraction(frames, FPS)
        if (
            len(streams) != 1 + int(audio is not None)
            or not 1 <= frames <= MAX_FRAMES
            or video["codec_name"] != "h264"
            or (video["width"], video["height"]) != (1920, 1080)
            or video["pix_fmt"] != "yuv420p"
            or Fraction(video["r_frame_rate"]) != FPS
            or Fraction(video["avg_frame_rate"]) != FPS
            or int(video["start_pts"]) != 0
            or clock * int(video["duration_ts"]) != duration
        ):
            raise ValueError
        if audio is not None:
            delta = abs(
                Fraction(audio["time_base"]) * int(audio["duration_ts"]) - duration
            )
            if (
                audio["codec_name"] != "aac"
                or int(audio["sample_rate"]) != RATE
                or audio["channels"] != 2
                or int(audio["start_pts"]) != 0
                or delta > (0 if joined else Fraction(1, 500))
            ):
                raise ValueError
    except (KeyError, StopIteration, TypeError, ValueError, ZeroDivisionError) as exc:
        raise RenderError(
            f"Expected completed H.264 1080p24 with optional synchronized 48 kHz stereo AAC: {path.name}"
        ) from exc
    if audio is not None:
        _audio_timing(path, audio)
    return _Clip(
        path,
        frames,
        audio is not None,
        _video_timing(path, frames, clock, joined=joined),
    )


def _normalize(clip: _Clip, folder: Path, index: int) -> tuple[Path, Path | None]:
    video = folder / f"video-{index:03d}.mp4"
    _run(
        [
            *_FFMPEG,
            *_LOCAL_MP4,
            "-i",
            str(clip.path),
            "-map",
            "0:v:0",
            "-map_metadata",
            "-1",
            "-map_chapters",
            "-1",
            "-c:v",
            "copy",
            "-video_track_timescale",
            str(_VIDEO_CLOCK),
            "-movie_timescale",
            str(RATE),
            str(video),
        ],
        _FFMPEG_TIMEOUT,
    )
    if not clip.audio:
        return video, None
    pcm = folder / f"audio-{index:03d}.pcm"
    samples = clip.frames * SAMPLES_PER_FRAME
    _run(
        [
            *_FFMPEG,
            *_LOCAL_MP4,
            "-i",
            str(clip.path),
            "-map",
            "0:a:0",
            "-af",
            f"apad=whole_len={samples},atrim=end_sample={samples}",
            "-c:a",
            "pcm_s16le",
            "-ac",
            "2",
            "-ar",
            str(RATE),
            "-f",
            "s16le",
            str(pcm),
        ],
        _FFMPEG_TIMEOUT,
    )
    if pcm.stat().st_size != samples * _PCM_BYTES_PER_SAMPLE_FRAME:
        raise RenderError(f"Unable to align AAC samples: {clip.path.name}")
    return video, pcm


def _write_manifest(
    path: Path, clips: list[_Clip], normalized: dict[Path, tuple[Path, Path | None]]
) -> None:
    lines = ["ffconcat version 1.0"]
    frames, previous_us = 0, 0
    for clip in clips:
        frames += clip.frames
        # Round cumulative boundaries, not individual durations. This keeps
        # each segment offset within half a microsecond of its 24 fps time.
        next_us = (frames * 1_000_000 + FPS // 2) // FPS
        seconds, micros = divmod(next_us - previous_us, 1_000_000)
        lines.extend(
            (
                f"file {normalized[clip.path][0].name}",
                f"duration {seconds}.{micros:06d}",
            )
        )
        previous_us = next_us
    path.write_text("\n".join(lines) + "\n", encoding="ascii")


def _write_pcm(
    path: Path, clips: list[_Clip], normalized: dict[Path, tuple[Path, Path | None]]
) -> None:
    zeros = bytes(1024 * 1024)
    with path.open("wb") as output:
        for clip in clips:
            pcm = normalized[clip.path][1]
            if pcm is not None:
                with pcm.open("rb") as source:
                    copyfileobj(source, output, length=len(zeros))
            else:
                remaining = (
                    clip.frames * SAMPLES_PER_FRAME * _PCM_BYTES_PER_SAMPLE_FRAME
                )
                while remaining:
                    count = min(remaining, len(zeros))
                    output.write(zeros[:count])
                    remaining -= count


def concatenate(inputs: list[Path], output: Path) -> dict:
    """Atomically join complete KAE films. Copy video and align optional audio."""
    if not 1 <= len(inputs) <= MAX_CLIPS:
        raise RenderError(f"Concatenation requires 1–{MAX_CLIPS} completed MP4 inputs")
    try:
        unique: dict[Path, _Clip] = {}
        clips = []
        total = 0
        for path in inputs:
            if path.suffix.lower() != ".mp4" or path.is_symlink() or not path.is_file():
                raise RenderError(f"Expected a local regular MP4: {path}")
            path = path.resolve()
            if path not in unique:
                unique[path] = _inspect(path)
            clip = unique[path]
            total += clip.frames
            if total > MAX_FRAMES:
                raise RenderError("Concatenation exceeds 30 minutes at 24 fps")
            clips.append(clip)
        sound = any(clip.audio for clip in clips)
        delay = max(clip.reorder_delay for clip in clips)

        with TemporaryDirectory(
            dir=output.parent.absolute(), prefix=".kae-concat-"
        ) as temporary:
            folder = Path(temporary)
            normalized = {
                path: _normalize(clip, folder, index)
                for index, (path, clip) in enumerate(unique.items())
            }
            manifest = folder / "inputs.ffconcat"
            _write_manifest(manifest, clips, normalized)
            command = [
                *_FFMPEG,
                "-protocol_whitelist",
                "file",
                "-f",
                "concat",
                "-safe",
                "1",
                "-i",
                manifest.name,
            ]
            if sound:
                pcm = folder / "joined.pcm"
                _write_pcm(pcm, clips, normalized)
                command.extend(
                    [
                        "-protocol_whitelist",
                        "file",
                        "-f",
                        "s16le",
                        "-ar",
                        str(RATE),
                        "-ac",
                        "2",
                        "-i",
                        pcm.name,
                    ]
                )
            command.extend(["-map", "0:v:0"])
            if sound:
                command.extend(["-map", "1:a:0", "-c:a", "aac", "-b:a", "192k"])
            staged = folder / "joined.mp4"
            command.extend(
                [
                    "-c:v",
                    "copy",
                    # Independent clips can have different initial decode
                    # delays. Make DTS monotonic without changing presentation PTS.
                    "-bsf:v",
                    f"setts=pts=PTS:dts=(N-{delay})*{_VIDEO_STEP}:duration={_VIDEO_STEP}:time_base=1/{_VIDEO_CLOCK}",
                    "-video_track_timescale",
                    str(_VIDEO_CLOCK),
                    "-movie_timescale",
                    str(RATE),
                    "-movflags",
                    "+faststart",
                    "-map_metadata",
                    "-1",
                    "-map_chapters",
                    "-1",
                    staged.name,
                ]
            )
            _run(command, _FFMPEG_TIMEOUT, cwd=folder)
            verified = _inspect(staged, joined=True)
            if verified.frames != total or verified.audio != sound:
                raise RenderError(
                    "Joined output does not match expected video and audio streams"
                )
            staged.replace(output)
    except OSError as exc:
        raise RenderError(f"Unable to concatenate local MP4 files: {exc}") from exc
    return {
        "frames": total,
        "fps": FPS,
        "duration_seconds": total / FPS,
        "audio": sound,
    }

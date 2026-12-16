"""Run an isolated Blender process. No bpy import in the KAE runtime."""

from contextlib import ExitStack
import fcntl
import json
from pathlib import Path
from shutil import which
import struct
import zlib
import subprocess
from tempfile import TemporaryDirectory
from uuid import uuid4


class RenderError(RuntimeError):
    """Preview execution did not produce a complete image sequence."""


def render(root: Path, packet: dict, *, wav: Path | None = None) -> dict:
    """Serialize local previews per workspace and publish only complete sequences."""
    outputs = root / "outputs"
    if outputs.is_symlink():
        raise RenderError("outputs must be a workspace directory")
    outputs.mkdir(exist_ok=True)
    movie = packet.get("profile") in ("studio", "cycles_movie")
    if movie and which("ffmpeg") is None:
        raise RenderError("FFmpeg executable was not found on PATH")
    prefix = "movie" if movie else "preview"
    destination = outputs / f"{prefix}-{uuid4().hex}"
    with ExitStack() as stack:
        lock = stack.enter_context((outputs / ".render.lock").open("a"))
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise RenderError("A preview is already running in this workspace") from exc
        temp = Path(stack.enter_context(TemporaryDirectory(dir=outputs)))
        stage = temp / "sequence"
        stage.mkdir()
        receipt = {}
        count = 0
        devices = []
        for index, shot in enumerate(packet.get("shots", [packet]), 1):
            if shot.get("profile") == "studio":
                _render_shot(stage, temp, shot)
            elif "shots" in packet:
                # Isolate the retry so that an auto fallback cannot replace
                # frames produced by an earlier shot.
                with TemporaryDirectory(dir=temp) as work:
                    shot_temp = Path(work)
                    shot_stage = shot_temp / "sequence"
                    shot_stage.mkdir()
                    rendered, info = _cycles_render(shot_stage, shot_temp, shot)
                    for frame in shot["frames"]:
                        name = f"frame-{frame['number']:04d}.png"
                        (rendered / name).replace(stage / name)
                    devices.append({"shot": index, "device": info["device"]})
            else:
                stage, receipt = _cycles_render(stage, temp, shot)
            count += len(shot["frames"])
        if devices:
            receipt["devices"] = devices
        if movie:
            from ..video import encode

            video = encode(stage, packet["fps"])
            if wav is not None:
                from ..audio import mux

                mux(video, wav, temp / "sound.mp4")
                (temp / "sound.mp4").replace(video)
            ready = temp / "ready"
            ready.mkdir()
            video.rename(ready / video.name)
            ready.rename(destination)
        else:
            stage.rename(destination)
    return {
        "path": str(
            (destination / video.name if movie else destination).relative_to(root)
        ),
        **receipt,
        "frames": count,
        "fps": packet["fps"],
        "resolution": packet["settings"]["resolution"],
    }


def verify_png(path: Path, resolution: list[int]) -> None:
    """Check the noninterlaced 8-bit RGB PNG stream written by the driver."""
    width, height = resolution
    expected_header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    failure = RenderError(f"Invalid or incomplete PNG: {path.name}")
    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise failure
    pos = 8
    compressed = bytearray()
    while pos + 12 <= len(data):
        length, tag = struct.unpack_from(">I4s", data, pos)
        end = pos + 8 + length
        if (
            end + 4 > len(data)
            or zlib.crc32(data[pos + 4 : end]) != struct.unpack_from(">I", data, end)[0]
        ):
            raise failure
        content = data[pos + 8 : end]
        if pos == 8:
            if tag != b"IHDR" or content != expected_header:
                raise failure
        elif tag == b"IDAT":
            compressed.extend(content)
        elif tag == b"IEND":
            if length or end + 4 != len(data) or not compressed:
                raise failure
            stride = 1 + width * 3
            stream = zlib.decompressobj()
            try:
                rows = stream.decompress(compressed, height * stride + 1)
            except zlib.error as exc:
                raise failure from exc
            if (
                len(rows) != height * stride
                or not stream.eof
                or stream.unused_data
                or max(rows[::stride]) > 4
            ):
                raise failure
            return
        elif tag == b"IHDR" or compressed:
            raise failure
        pos = end + 4
    raise failure


def _render_shot(
    stage: Path, temp: Path, packet: dict, *, lock_fd: int | None = None
) -> None:
    (stage / "packet.json").write_text(
        json.dumps(packet, allow_nan=False), encoding="utf-8"
    )
    command = [
        "blender",
        "--background",
        "--factory-startup",
        "--disable-autoexec",
        "--threads",
        "6",
        "--python-exit-code",
        "1",
        "--python",
        str(Path(__file__).with_name("driver.py")),
        "--",
        str(stage),
    ]
    log = temp / "blender.log"
    with log.open("wb") as stream:
        result = subprocess.run(
            command,
            stdin=subprocess.DEVNULL,
            pass_fds=() if lock_fd is None else (lock_fd,),
            stdout=stream,
            stderr=subprocess.STDOUT,
        )
    if result.returncode:
        with log.open("rb") as stream:
            stream.seek(max(0, log.stat().st_size - 1200))
            detail = stream.read().decode("utf-8", errors="replace")
            for line in detail.splitlines():
                if line.startswith("RuntimeError: CUDA required:"):
                    raise RenderError(line.removeprefix("RuntimeError: "))
            raise RenderError(detail)
    for frame in packet["frames"]:
        path = stage / f"frame-{frame['number']:04d}.png"
        if not path.is_file():
            raise RenderError(f"Missing frame: {path.name}")
        verify_png(path, packet["settings"]["resolution"])
    (stage / "packet.json").unlink()


def _receipt(stage: Path, requested: str) -> dict:
    path = stage / "device.json"
    info = read_device(path, requested)
    path.unlink()
    return info


def read_device(path: Path, requested: str) -> dict:
    if path.is_symlink():
        raise RenderError("Unexpected device report link")
    try:
        info = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise RenderError("Blender did not report its Cycles device") from exc
    if (
        not isinstance(info, dict)
        or info.get("requested") != requested
        or info.get("selected") not in ("cpu", "cuda")
        or (requested != "auto" and requested != info["selected"])
        or not isinstance(info.get("devices"), list)
        or not all(isinstance(d, str) and d for d in info["devices"])
        or (info["selected"] == "cuda") != bool(info["devices"])
        or (info.get("reason") is not None and not isinstance(info["reason"], str))
    ):
        raise RenderError("Unexpected Cycles device report")
    return info


def _cycles_render(stage: Path, temp: Path, shot: dict) -> tuple[Path, dict]:
    requested = shot.get("device", "cpu")
    try:
        _render_shot(stage, temp, shot)
    except RenderError as exc:
        if requested != "auto":
            raise
        # Never publish a mixture of partial GPU frames and CPU replacements.
        if (stage / "device.json").exists() and _receipt(stage, requested)[
            "selected"
        ] == "cpu":
            raise
        retry = temp / "cpu-retry"
        retry.mkdir()
        _render_shot(retry, temp, shot | {"device": "cpu"})
        info = _receipt(retry, "cpu")
        info.update(
            requested="auto",
            reason=f"Blender auto render failed; retried on CPU: {str(exc)[-350:]}",
        )
        return retry, {"device": info}
    return stage, {"device": _receipt(stage, requested)}

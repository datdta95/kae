"""Reuse validated images only when the renderer inputs match through that frame."""

from collections.abc import Iterator
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

from . import __version__
from .backends.blender import RenderError
from .core.project import Conflict


def visual_keys(
    shots: list[dict], devices: dict[int, dict] | None = None
) -> dict[int, str]:
    """Each shot starts fresh. Earlier frames can affect rig and prop state."""
    keys = {}
    for index, shot in enumerate(shots, 1):
        state = sha256(__version__.encode("ascii"))
        if shot.get("profile") == "cycles_movie":
            # An unbound job must first render with its own device. An auto
            # request describes a preference, never the provenance of a frame.
            device = (devices or {}).get(index)
            if device is None:
                continue
            state.update(
                json.dumps(
                    [device["selected"], device["signature"]], separators=(",", ":")
                ).encode()
            )
        static = {k: v for k, v in shot.items() if k != "frames"}
        state.update(
            json.dumps(static, allow_nan=False, separators=(",", ":")).encode()
        )
        for frame in shot["frames"]:
            state.update(
                json.dumps(frame, allow_nan=False, separators=(",", ":")).encode()
            )
            keys[frame["number"]] = state.hexdigest()
    return keys


def save(db: sqlite3.Connection, job: int, stage: Path, keys: dict[int, str]) -> None:
    """Pin the validated checkpoint digests in the job completion transaction."""
    db.execute("DELETE FROM images WHERE job=?", (job,))
    db.executemany(
        "INSERT INTO images(job,frame,visual,digest) VALUES (?,?,?,?)",
        (
            (job, n, key, (stage / f"frame-{n:04d}.sha256").read_bytes())
            for n, key in keys.items()
        ),
    )


def source_index(
    db: sqlite3.Connection, source: int, job: int
) -> dict[int, tuple[str, bytes]]:
    if source == job:
        raise Conflict("Choose another completed job as the frame source")
    row = db.execute("SELECT status FROM jobs WHERE id=?", (source,)).fetchone()
    if row is None:
        raise FileNotFoundError(f"Unknown job {source}")
    if row[0] != "complete":
        raise Conflict("Frame source must be a completed job")
    return {
        n: (key, digest)
        for n, key, digest in db.execute(
            "SELECT frame,visual,digest FROM images WHERE job=?", (source,)
        )
    }


def restore(
    stage: Path,
    source: int,
    index: dict[int, tuple[str, bytes]],
    keys: dict[int, str],
    wanted: set[int],
) -> Iterator[int]:
    """Use independent files so edits or pruning never damage another job."""
    folder = stage.parent.parent / str(source)
    frames = folder / "frames"
    if folder.is_symlink() or frames.is_symlink():
        raise RenderError("Unexpected link in source frame cache")
    with TemporaryDirectory(dir=stage.parent) as tmp:
        for n in sorted(wanted):
            if n not in index or index[n][0] != keys.get(n):
                continue
            path = frames / f"frame-{n:04d}.png"
            stamp = path.with_suffix(".sha256")
            if path.is_symlink() or stamp.is_symlink():
                raise RenderError("Unexpected link in source frame cache")
            expected = index[n][1]
            try:
                if (
                    not path.is_file()
                    or not stamp.is_file()
                    or stamp.read_bytes() != expected
                ):
                    continue
                if path.stat().st_size > 9 * 1024**2:
                    continue
                data = path.read_bytes()
            except FileNotFoundError:
                continue
            if sha256(data).hexdigest().encode() != expected:
                continue
            image = Path(tmp) / path.name
            image.write_bytes(data)
            marker = Path(tmp) / stamp.name
            marker.write_bytes(expected)
            image.replace(stage / path.name)
            marker.replace(stage / stamp.name)
            yield n

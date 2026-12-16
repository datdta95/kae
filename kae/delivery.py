"""Verified movie delivery and explicit management of job checkpoints."""

from contextlib import closing
import fcntl
import json
import sqlite3
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Annotated

from pydantic import Field

from .backends.blender import RenderError
from .backends.concat import concatenate
from .bundle import file_hash
from .core.project import Conflict
from .core.validation import Name, Version
from .core.workspace import _publish_config
from .production import connect, directory, episode_info, job_info, checkpoint
from .scene.geometry import Data


class Film(Data):
    schema_version: Version
    id: Name
    jobs: list[Annotated[int, Field(ge=1, lt=2**63)]] = Field(
        min_length=1, max_length=240
    )


def job_folder(root: Path, key: int) -> Path:
    return directory(directory(root / "outputs/jobs") / str(key))


def verified(root: Path, job: dict) -> Path:
    path = job_folder(root, job["id"]) / "movie.mp4"
    if (
        job["status"] != "complete"
        or job["path"] != str(path.relative_to(root))
        or path.is_symlink()
        or not path.is_file()
        or file_hash(path) != job["digest"]
    ):
        raise Conflict(f"Job {job['id']} needs a complete, verified movie")
    return path


def write_report(path: Path, data: dict) -> None:
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )


def build(root: Path, plan: Film) -> dict:
    sources = {}
    devices = {}
    with closing(connect(root, readonly=True)) as db:
        for key in dict.fromkeys(plan.jobs):
            job = job_info(db, key)
            sources[key] = (verified(root, job), job["digest"])
            if "devices" in job:
                devices[str(key)] = job["devices"]
    films = directory(root / "outputs/films")
    target = films / plan.id
    if target.exists() or target.is_symlink():
        raise Conflict("Film ID already exists")
    with TemporaryDirectory(dir=films) as temp:
        work = Path(temp) / "publish"
        work.mkdir()
        movie = work / "movie.mp4"
        for key, (source, digest) in sources.items():
            copy = Path(temp) / f"{key}.mp4"
            shutil.copyfile(source, copy)
            if file_hash(copy) != digest:
                raise Conflict(f"Job {key} changed during film assembly")
            sources[key] = (copy, digest)
        stats = concatenate([sources[i][0] for i in plan.jobs], movie)
        report = dict(
            **plan.model_dump(),
            **stats,
            path=str((target / movie.name).relative_to(root)),
            sha256=file_hash(movie),
            sources={str(i): v[1] for i, v in sources.items()},
        )
        if devices:
            report["source_devices"] = devices
        write_report(work / "report.json", report)
        _publish_config(work, target)
    return report


def manage(db: sqlite3.Connection, root: Path, key: int, action: str) -> dict:
    with (root / "outputs/.render.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise Conflict("Workspace renderer is busy") from exc
        job = job_info(db, key)
        episode = episode_info(db, job["episode"])
        folder = job_folder(root, key)
        if action == "report":
            checked = job["status"] == "complete"
            if checked:
                verified(root, job)
            path = folder / "report.json"
            result = dict(
                job=job,
                episode=episode,
                verified=checked,
                timezone="UTC",
                path=str(path.relative_to(root)),
            )
            with TemporaryDirectory(dir=folder) as temp:
                staged = Path(temp) / path.name
                write_report(staged, result)
                staged.replace(path)
            return result
        stage = directory(folder / "frames")
        if action == "prune":
            verified(root, job)
            stamp = folder / "episode.sha256"
            if (
                stamp.is_symlink()
                or not stamp.is_file()
                or stamp.read_bytes() != episode["sha256"].encode()
            ):
                raise RenderError("Frame cache belongs to another snapshot")
        files = []
        frames = 0
        for i in range(1, episode["frames"] + 1):
            png = stage / f"frame-{i:04d}.png"
            pair = [png, png.with_suffix(".sha256")]
            if any(p.is_symlink() for p in pair):
                raise RenderError("Unexpected link in cache")
            if action == "prune" and not checkpoint(stage, i):
                continue
            files.extend(p for p in pair if p.is_file())
            frames += int(png.is_file())
        size = sum(p.stat().st_size for p in files)
        if action == "prune":
            for p in files:
                p.unlink()
            with db:
                db.execute("DELETE FROM images WHERE job=?", (key,))
                db.execute(
                    "INSERT INTO events(job,status,completed) VALUES (?,'pruned',?)",
                    (key, job["completed"]),
                )
        return dict(job=key, frames=frames, bytes=size, pruned=action == "prune")

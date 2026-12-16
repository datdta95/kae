"""Local episode snapshots and a single-worker, restartable preview queue."""

from contextlib import closing
import fcntl
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import subprocess
from tempfile import TemporaryDirectory

from . import __version__, bundle, frame_cache
from .backends import audio, video
from .backends.blender import RenderError, _render_shot, read_device, verify_png
from .core.project import Conflict
from .core.validation import Name, Text, Version
from .render.timeline import Timeline, prepare
from .scene.geometry import Data


class Episode(Data):
    schema_version: Version
    id: Name
    name: Text
    timeline: Timeline


def directory(path: Path) -> Path:
    if path.is_symlink():
        raise RenderError("Unexpected link in render storage")
    path.mkdir(exist_ok=True)
    return path


def connect(root: Path, *, readonly: bool = False) -> sqlite3.Connection:
    path = root / "outputs" / "queue.sqlite3"
    if path.parent.is_symlink() or path.is_symlink():
        raise RenderError("Unexpected queue database link")
    if readonly:
        db = sqlite3.connect(path.absolute().as_uri() + "?mode=ro", uri=True)
        db.row_factory = sqlite3.Row
        return db
    directory(path.parent)
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.executescript("""
    PRAGMA foreign_keys=ON;
    CREATE TABLE IF NOT EXISTS episodes(
      id TEXT PRIMARY KEY, metadata TEXT NOT NULL, definition TEXT NOT NULL,
      shots BLOB NOT NULL, wav BLOB, digest TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS packages(episode TEXT UNIQUE REFERENCES episodes(id),digest TEXT NOT NULL,archive BLOB NOT NULL);
    CREATE TABLE IF NOT EXISTS jobs(
      id INTEGER PRIMARY KEY, episode TEXT NOT NULL REFERENCES episodes(id),
      status TEXT NOT NULL, completed INTEGER NOT NULL DEFAULT 0,
      attempts INTEGER NOT NULL DEFAULT 0, error TEXT, path TEXT, digest TEXT);
    CREATE TABLE IF NOT EXISTS images(
      job INTEGER REFERENCES jobs(id), frame INTEGER, visual TEXT NOT NULL,
      digest BLOB NOT NULL, PRIMARY KEY(job,frame));
    CREATE TABLE IF NOT EXISTS render_devices(
      job INTEGER REFERENCES jobs(id), shot INTEGER, receipt TEXT NOT NULL,
      PRIMARY KEY(job,shot));
    CREATE TABLE IF NOT EXISTS reuse(
      job INTEGER REFERENCES jobs(id), attempt INTEGER, source INTEGER REFERENCES jobs(id),
      frames INTEGER NOT NULL, PRIMARY KEY(job,attempt));
    CREATE TABLE IF NOT EXISTS events(
      job INTEGER REFERENCES jobs(id), time TEXT DEFAULT CURRENT_TIMESTAMP,
      status TEXT, completed INTEGER, error TEXT);
    """)
    return db


def freeze(db: sqlite3.Connection, root: Path, project: str, episode: Episode) -> dict:
    with TemporaryDirectory(prefix="kae-freeze-") as folder:
        path = Path(folder) / "source.zip"
        archive = bundle.Archive(path, episode)
        with archive.zip:
            report, shots, wav = prepare(
                root, project, episode.timeline, Path(folder), archive=archive
            )
            soundtrack = wav.read_bytes() if wav else b""
            payload = json.dumps(shots, allow_nan=False, separators=(",", ":")).encode()
            metadata = dict(
                id=episode.id,
                name=episode.name,
                project=project,
                version=__version__,
                **report,
            )
            digest = sha256(payload + soundtrack).hexdigest()
            archive.finish(metadata, digest)
        try:
            with db:
                db.execute(
                    "INSERT INTO episodes VALUES (?,?,?,?,?,?)",
                    (
                        episode.id,
                        json.dumps(metadata),
                        episode.model_dump_json(),
                        payload,
                        soundtrack,
                        digest,
                    ),
                )
                bundle.store(db, episode.id, path)
        except sqlite3.IntegrityError as exc:
            raise Conflict(f"Episode {episode.id} already exists") from exc
    return metadata | {"sha256": digest}


def episode_info(db: sqlite3.Connection, key: str) -> dict:
    row = db.execute(
        "SELECT metadata,definition,digest FROM episodes WHERE id=?", (key,)
    ).fetchone()
    if not row:
        raise FileNotFoundError(f"Unknown episode {key}")
    return json.loads(row["metadata"]) | {
        "sha256": row["digest"],
        "definition": json.loads(row["definition"]),
    }


def job_info(db: sqlite3.Connection, key: int) -> dict:
    row = db.execute("SELECT * FROM jobs WHERE id=?", (key,)).fetchone()
    if not row:
        raise FileNotFoundError(f"Unknown job {key}")
    extra = {}
    # A read-only connection can open a workspace created before 0.16.
    if db.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='reuse'"
    ).fetchone():
        reuse = [
            dict(r)
            for r in db.execute(
                "SELECT attempt,source,frames FROM reuse WHERE job=? ORDER BY attempt",
                (key,),
            )
        ]
        if reuse:
            extra["reuse"] = reuse
    if db.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='render_devices'"
    ).fetchone():
        devices = [
            {"shot": r["shot"], "device": json.loads(r["receipt"])}
            for r in db.execute(
                "SELECT shot,receipt FROM render_devices WHERE job=? ORDER BY shot",
                (key,),
            )
        ]
        if devices:
            extra["devices"] = devices
    return (
        dict(row)
        | extra
        | {
            "events": [
                dict(e)
                for e in db.execute(
                    "SELECT time,status,completed,error FROM events WHERE job=? ORDER BY rowid",
                    (key,),
                )
            ]
        }
    )


def enqueue(db: sqlite3.Connection, episode: str) -> dict:
    episode_info(db, episode)
    with db:
        key = db.execute(
            "INSERT INTO jobs(episode,status) VALUES (?,'queued')", (episode,)
        ).lastrowid
        db.execute(
            "INSERT INTO events(job,status,completed) VALUES (?,'queued',0)", (key,)
        )
    return job_info(db, key)


def checkpoint(stage: Path, n: int) -> bool:
    image = stage / f"frame-{n:04d}.png"
    stamp = image.with_suffix(".sha256")
    if image.is_symlink() or stamp.is_symlink():
        raise RenderError("Unexpected symbolic link in frame cache")
    if not image.is_file() or not stamp.is_file():
        return False
    if stamp.read_bytes() != sha256(image.read_bytes()).hexdigest().encode():
        return False
    try:
        verify_png(image, [1920, 1080])
    except RenderError:
        return False
    return True


def device_path(stage: Path, shot: int) -> Path:
    path = stage / f"device-{shot:04d}.json"
    if path.is_symlink():
        raise RenderError("Unexpected device report link")
    return path


def checkpoint_device(path: Path, shot: dict) -> dict:
    info = read_device(path, shot["device"])
    signature = info.get("signature")
    if (
        not isinstance(signature, list)
        or len(signature) != len(info["devices"]) + 1
        or not all(isinstance(value, str) and value for value in signature)
    ):
        raise RenderError("Unexpected Cycles checkpoint signature")
    return info


def render_batch(
    stage: Path,
    folder: Path,
    batch: dict,
    index: int,
    selected: list[int],
    devices: dict[int, dict],
    ready: set[int],
    lock_fd: int,
) -> None:
    cycles = batch.get("profile") == "cycles_movie"
    previous = devices.get(index)
    marker = None
    if cycles:
        marker = device_path(stage, index)
        batch.update(queue_shot=index, pinned_device=previous)
        if previous is None:
            marker.unlink(missing_ok=True)
    try:
        try:
            _render_shot(stage, folder, batch, lock_fd=lock_fd)
        except RenderError as exc:
            if (
                marker is None
                or previous is not None
                or batch["device"] != "auto"
                or not marker.is_file()
                or checkpoint_device(marker, batch)["selected"] != "cuda"
                or any(checkpoint(stage, n) for n in selected)
            ):
                raise
            batch["cpu_retry"] = (
                "Blender auto render failed; retried on CPU: " + str(exc)[-350:]
            )
            _render_shot(stage, folder, batch, lock_fd=lock_fd)
    finally:
        verified = {n for n in selected if checkpoint(stage, n)}
        if verified and marker is not None:
            devices[index] = checkpoint_device(marker, batch)
        ready.update(verified)


def validate_movie(path: Path, count: int, sound: bool) -> None:
    result = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-count_frames",
            "-show_streams",
            "-of",
            "json",
            str(path),
        ],
        capture_output=True,
    )
    try:
        streams = json.loads(result.stdout)["streams"]
        picture = streams[0]
        if (
            result.returncode
            or len(streams) != 1 + int(sound)
            or picture["codec_name"] != "h264"
            or picture["r_frame_rate"] != "24/1"
            or [picture["width"], picture["height"]] != [1920, 1080]
            or int(picture["nb_read_frames"]) != count
            or any(
                abs(float(s["duration"]) - count / 24) > 0.002
                or abs(float(s["start_time"])) > 0.002
                for s in streams
            )
            or (
                sound
                and (
                    streams[1]["codec_name"] != "aac"
                    or streams[1]["channels"] != 2
                    or streams[1]["sample_rate"] != "48000"
                )
            )
        ):
            raise ValueError
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        raise RenderError("Output streams do not match the frozen episode") from exc


def finish(folder: Path, stage: Path, count: int, soundtrack: bytes) -> Path:
    with TemporaryDirectory(dir=folder) as tmp:
        work = Path(tmp)
        for n in range(1, count + 1):
            name = f"frame-{n:04d}.png"
            (work / name).hardlink_to(stage / name)
        movie = video.encode(work, 24)
        if soundtrack:
            wav = work / "mix.wav"
            wav.write_bytes(soundtrack)
            audio.mux(movie, wav, movie)
        validate_movie(movie, count, bool(soundtrack))
        return movie.replace(folder / "movie.mp4")


def run_job(
    db: sqlite3.Connection,
    root: Path,
    key: int | None,
    limit: int | None,
    cache_mib: int | None = None,
    reuse_from: int | None = None,
) -> dict:
    outputs = directory(root / "outputs")
    with (outputs / ".render.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise Conflict("Workspace renderer is busy") from exc
        if key is None:
            row = db.execute(
                "SELECT id FROM jobs WHERE status IN ('queued','running','paused') ORDER BY id LIMIT 1"
            ).fetchone()
            if not row:
                return {"status": "idle"}
            key = row["id"]
        job = job_info(db, key)
        source = (
            frame_cache.source_index(db, reuse_from, key)
            if reuse_from is not None
            else None
        )
        folder = directory(directory(outputs / "jobs") / str(key))
        stage = directory(folder / "frames")
        movie = folder / "movie.mp4"
        if (
            job["status"] == "complete"
            and movie.is_file()
            and not movie.is_symlink()
            and sha256(movie.read_bytes()).hexdigest() == job["digest"]
        ):
            return job
        episode = db.execute(
            "SELECT * FROM episodes WHERE id=?", (job["episode"],)
        ).fetchone()
        ready = set()
        devices: dict[int, dict] = {}

        def record(status: str, error: str | None = None) -> None:
            path = str(movie.relative_to(root)) if status == "complete" else None
            digest = sha256(movie.read_bytes()).hexdigest() if path else None
            with db:
                if status == "complete":
                    frame_cache.save(
                        db, key, stage, frame_cache.visual_keys(shots, devices)
                    )
                db.execute("DELETE FROM render_devices WHERE job=?", (key,))
                db.executemany(
                    "INSERT INTO render_devices(job,shot,receipt) VALUES (?,?,?)",
                    [
                        (
                            key,
                            i,
                            json.dumps(
                                {k: v for k, v in d.items() if k != "signature"}
                            ),
                        )
                        for i, d in devices.items()
                    ],
                )
                db.execute(
                    "UPDATE jobs SET status=?,completed=?,attempts=attempts+?,error=?,path=?,digest=? WHERE id=?",
                    (
                        status,
                        len(ready),
                        int(status == "running"),
                        error,
                        path,
                        digest,
                        key,
                    ),
                )
                db.execute(
                    "INSERT INTO events(job,status,completed,error) VALUES (?,?,?,?)",
                    (key, status, len(ready), error),
                )

        try:
            if (
                sha256(episode["shots"] + episode["wav"]).hexdigest()
                != episode["digest"]
            ):
                raise RenderError("Episode snapshot checksum mismatch")
            metadata = json.loads(episode["metadata"])
            if metadata["version"] != __version__:
                raise RenderError(
                    "Render with the KAE version used to freeze this episode"
                )
            # Job numbers can be reused if a workspace database is restored.
            # Never adopt orphaned frames from a different episode.
            stamp = folder / "episode.sha256"
            if stamp.is_symlink():
                raise RenderError("Unexpected snapshot marker link")
            if not any(stage.iterdir()):
                with TemporaryDirectory(dir=folder) as temp:
                    marker = Path(temp) / stamp.name
                    marker.write_text(episode["digest"], encoding="ascii")
                    marker.replace(stamp)
            if not stamp.is_file() or stamp.read_bytes() != episode["digest"].encode():
                raise RenderError("Frame cache belongs to another snapshot")
            shots = json.loads(episode["shots"])
            numbers = range(1, metadata["frames"] + 1)
            for index, shot in enumerate(shots, 1):
                proven = {
                    f["number"]
                    for f in shot["frames"]
                    if checkpoint(stage, f["number"])
                }
                if proven and shot.get("profile") == "cycles_movie":
                    devices[index] = checkpoint_device(device_path(stage, index), shot)
                ready.update(proven)
            record("running")
            pending = [i for i in numbers if i not in ready]
            if pending and cache_mib is not None:
                used = sum(
                    p.stat().st_size
                    for p in stage.iterdir()
                    if not p.is_symlink() and p.is_file()
                )
                room = (cache_mib * 1024**2 - used) // (1920 * 1080 * 4 + 65536)
                if room < 1:
                    record("paused", "Increase --cache-mib to resume")
                    return job_info(db, key)
                limit = min(limit or len(pending), room)
            wanted = set(pending[:limit])
            if source is not None:
                reused: set[int] = set()
                try:
                    reused.update(
                        frame_cache.restore(
                            stage,
                            reuse_from,
                            source,
                            frame_cache.visual_keys(shots, devices),
                            wanted,
                        )
                    )
                finally:
                    # Record fully published copies even when a later frame fails.
                    ready.update(reused)
                    with db:
                        db.execute(
                            "INSERT INTO reuse(job,attempt,source,frames) VALUES (?,?,?,?)",
                            (key, job["attempts"] + 1, reuse_from, len(reused)),
                        )
                wanted.difference_update(reused)
            for index, shot in enumerate(shots, 1):
                selected = [
                    f["number"] for f in shot["frames"] if f["number"] in wanted
                ]
                if not selected:
                    continue
                prefix = [f for f in shot["frames"] if f["number"] <= selected[-1]]
                batch = shot | dict(frames=prefix, skip=sorted(ready), checkpoint=True)
                render_batch(
                    stage, folder, batch, index, selected, devices, ready, lock.fileno()
                )
                if not set(selected) <= ready:
                    raise RenderError("Missing frame checkpoint")
                with db:
                    db.execute(
                        "UPDATE jobs SET completed=? WHERE id=?", (len(ready), key)
                    )
            if len(ready) == len(numbers):
                finish(folder, stage, len(ready), episode["wav"])
                record("complete")
            else:
                record("paused")
        except KeyboardInterrupt:
            record("paused", "Interrupted")
        except Exception as exc:
            record("failed", str(exc)[:500])
            raise
        return job_info(db, key)


def dispatch(
    root: Path,
    command: str,
    action: str,
    name: str | None,
    limit: int | None,
    episode,
    cache_mib: int | None = None,
    reuse_from: int | None = None,
) -> dict:
    try:
        from . import delivery

        if command == "film":
            return delivery.build(root, episode)
        readonly = action in ("list", "info")
        if readonly and not (root / "outputs" / "queue.sqlite3").exists():
            if action == "list":
                return {"entries": []}
            raise FileNotFoundError(f"Unknown {command} entry {name}")
        with closing(connect(root, readonly=readonly)) as db:
            if command == "episode":
                if action == "add":
                    return freeze(db, root, name, episode)
                if action == "pack":
                    return bundle.export(
                        db, root, directory(root / "outputs/packages"), name
                    )
                if action == "info":
                    return episode_info(db, name)
                return {
                    "entries": [
                        json.loads(r[0])
                        for r in db.execute("SELECT metadata FROM episodes ORDER BY id")
                    ]
                }
            if action == "add":
                return enqueue(db, name)
            if action == "list":
                return {
                    "entries": [
                        dict(r) for r in db.execute("SELECT * FROM jobs ORDER BY id")
                    ]
                }
            key = int(name) if name else None
            if key is not None and not 1 <= key < 2**63:
                raise ValueError("Expected a positive job ID")
            if action == "info":
                job = job_info(db, key)
                if job["status"] == "running":
                    stage = root / "outputs" / "jobs" / str(key) / "frames"
                    job["checkpoints"] = sum(1 for _ in stage.glob("frame-????.sha256"))
                return job
            if action in ("cache", "prune", "report"):
                return delivery.manage(db, root, key, action)
            return run_job(db, root, key, limit, cache_mib, reuse_from)
    except sqlite3.Error as exc:
        raise RenderError(f"Local queue failed: {exc}") from exc

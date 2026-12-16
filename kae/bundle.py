"""Portable episode inputs captured from validated objects and decoded WAV sources."""

from hashlib import sha256, file_digest
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED, ZipInfo

from .scene import Actor
from .backends.blender import RenderError


class Archive:
    def __init__(self, path: Path, episode):
        self.zip = ZipFile(path, "x")
        self.definition = episode.model_dump(mode="json")
        self.hashes = {}

    def write(self, name: str, value: bytes) -> None:
        self.hashes[name] = sha256(value).hexdigest()
        info = ZipInfo(name)
        info.compress_type = ZIP_DEFLATED
        self.zip.writestr(info, value)

    def mkdir(self, name: str) -> None:
        entry = ZipInfo(name)
        entry.CRC = 0
        entry.external_attr = (0o40755 << 16) | 0x10
        self.zip.mkdir(entry)

    def document(self, name: str, value: dict) -> None:
        self.write(
            name,
            json.dumps(value, ensure_ascii=False, allow_nan=False, indent=2).encode(),
        )

    def project(self, project, scenes, actors, clips, plan) -> None:
        # Only the referenced v2 definitions enter the portable workspace.
        selected = {s.clip: clips[s.clip] for s in plan.shots}
        stages = {c.scene_id: scenes[c.scene_id] for c in selected.values()}
        cast = {
            o.character_id: actors[o.character_id]
            for s in stages.values()
            for o in s.objects
            if isinstance(o, Actor)
        }
        prefix = f"projects/{project.name}/"
        doc = project.model_dump(mode="json")
        for key, folder, items in (
            ("characters", "characters", cast),
            ("scenes", "scenes", stages),
            ("animations", "assets", selected),
        ):
            doc[key] = []
            self.mkdir(prefix + folder + "/")
            for i, item in enumerate(items.values()):
                path = f"{folder}/{i}.json"
                self.write(prefix + path, item.model_dump_json().encode())
                doc[key].append(path)
        self.mkdir(prefix + "dialogue/")
        self.document(prefix + "episode.json", doc)
        self.document("config/defaults.json", {"seed": 0, "log_level": "INFO"})
        self.document("config/engine.json", {})

    def audio(self, index: int, data: bytes) -> None:
        digest = sha256(data).hexdigest()
        path = f"audio/{digest}.wav"
        if path not in self.hashes:
            self.write(path, data)
        self.definition["timeline"]["audio"][index].update(file=path, sha256=digest)

    def finish(self, metadata: dict, digest: str) -> None:
        self.document("episode.json", self.definition)
        self.document(
            "manifest.json",
            dict(
                episode=metadata["id"],
                version=metadata["version"],
                project=metadata["project"],
                project_id=metadata["project_id"],
                revision=metadata["revision"],
                snapshot_sha256=digest,
                files=self.hashes,
            ),
        )
        self.zip.writestr(
            ZipInfo("SHA256SUMS"),
            "".join(f"{v}  {k}\n" for k, v in sorted(self.hashes.items())),
        )


def file_hash(path: Path) -> str:
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def store(db: sqlite3.Connection, key: str, path: Path) -> None:
    row = db.execute(
        "INSERT INTO packages(episode,digest,archive) VALUES (?,?,zeroblob(?))",
        (key, file_hash(path), path.stat().st_size),
    ).lastrowid
    with db.blobopen("packages", "archive", row) as blob, path.open("rb") as source:
        while chunk := source.read(1024 * 1024):
            blob.write(chunk)


def export(db: sqlite3.Connection, root: Path, folder: Path, key: str) -> dict:
    row = db.execute(
        "SELECT rowid,digest FROM packages WHERE episode=?", (key,)
    ).fetchone()
    if row is None:
        raise FileNotFoundError(
            f"No packaged inputs for {key}. Freeze with KAE 0.13 first"
        )
    target = folder / f"{key}.zip"
    with TemporaryDirectory(dir=folder) as tmp:
        path = Path(tmp) / "package.zip"
        with (
            db.blobopen("packages", "archive", row[0], readonly=True) as blob,
            path.open("xb") as out,
        ):
            while chunk := blob.read(1024 * 1024):
                out.write(chunk)
        if file_hash(path) != row[1]:
            raise RenderError("Episode archive checksum mismatch")
        path.replace(target)
    return dict(
        path=str(target.relative_to(root)), sha256=row[1], bytes=target.stat().st_size
    )

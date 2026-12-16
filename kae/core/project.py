"""Portable projects with validated, serialized metadata writes on Debian."""

import fcntl
import json
import os
import re
import sqlite3
import tempfile
from contextlib import closing, contextmanager
from pathlib import Path
from uuid import uuid4

from ..animation import Animation
from ..definitions import definition
from ..scene import Scene, Actor
from ..character import Character
from .config import load_config
from .validation import Definition, Invalid, Project, decode, validate

META = "episode.json"
DIRECTORIES = ("scenes", "characters", "dialogue", "assets")
REFERENCES = ("scenes", "characters", "animations")


class Conflict(ValueError):
    """The project changed since the caller read it."""


def inside(root: Path, relative: str) -> Path:
    """Resolve a project-relative path, rejecting escapes including symlinks."""
    part = Path(relative)
    if part.is_absolute() or ".." in part.parts or "\\" in relative or "\0" in relative:
        raise Invalid("Expected a relative path inside the project", relative)
    resolved = (root / part).resolve()
    if resolved == root or not resolved.is_relative_to(root):
        raise Invalid("Path leaves project", relative)
    return resolved


class ProjectManager:
    """Create, read, check and update projects in a workspace.

    After an operation, warning reports a catalog failure for that operation.
    """

    def __init__(self, root: Path):
        self.root = root.resolve()
        self.projects = self.root / "projects"
        self.warning: str | None = None

    def directory(self, name: str) -> Path:
        if not re.fullmatch("[a-zA-Z0-9_-]+", name):
            raise Invalid(
                "Use letters, digits, _ or - for the directory name", META, "/name"
            )
        folder = self.projects / name
        if self.projects.is_symlink() or folder.is_symlink():
            raise Invalid("Project roots cannot be symlinks", name)
        return folder

    @contextmanager
    def _lock(self):
        fd = os.open(self.projects, os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            yield
        finally:
            os.close(fd)

    def _catalog(self, p: Project) -> None:
        db = self.projects / ".catalog.sqlite3"
        try:
            if db.is_symlink():
                raise OSError("Catalog cannot be a symlink")
            with closing(sqlite3.connect(db)) as conn, conn:
                conn.execute(
                    "CREATE TABLE IF NOT EXISTS projects (name TEXT PRIMARY KEY, project_id TEXT, title TEXT, revision INTEGER)"
                )
                conn.execute(
                    "INSERT OR REPLACE INTO projects VALUES (?,?,?,?)",
                    (p.name, p.project_id, p.title, p.revision),
                )
        except (sqlite3.Error, OSError, OverflowError) as exc:
            self.warning = f"Catalog not updated: {exc}"

    def _check(
        self, folder: Path, p: Project
    ) -> tuple[dict[str, Scene], dict[str, Character], dict[str, Animation]]:
        if folder.name != p.name:
            raise Invalid("Name must match directory", META, "/name")
        for directory in DIRECTORIES:
            if not inside(folder, directory).is_dir():
                raise FileNotFoundError(f"Missing directory: {directory}")
        load_config(self.root, p.config)
        scenes = {}
        characters = {}
        scene_paths = {}
        clips = {}
        for kind in REFERENCES:
            ids = set()
            for index, relative in enumerate(getattr(p, kind)):
                try:
                    path = inside(folder, relative)
                except (Invalid, OSError) as exc:
                    raise Invalid(
                        f"Invalid project path: {relative}", META, f"/{kind}/{index}"
                    ) from exc
                if not path.is_file() or path.suffix != ".json":
                    raise Invalid(
                        "Expected an existing JSON file", META, f"/{kind}/{index}"
                    )
                item = definition(
                    kind[:-1],
                    decode(path.read_text(encoding="utf-8"), relative),
                    relative,
                )
                if item.id in ids:
                    raise Invalid(f"Duplicate {kind} ID", relative, "/id")
                ids.add(item.id)
                if isinstance(item, Scene):
                    scenes[item.id] = item
                    scene_paths[item.id] = relative
                elif isinstance(item, Character):
                    characters[item.id] = item
                elif isinstance(item, Animation):
                    if item.scene_id not in scenes:
                        raise Invalid(
                            "Animation needs a registered v2 scene",
                            relative,
                            "/scene_id",
                        )
                    try:
                        item.validate_scene(scenes[item.scene_id])
                    except ValueError as exc:
                        raise Invalid(str(exc), relative) from exc
                    clips[item.id] = item
        for scene in scenes.values():
            for i, obj in enumerate(scene.objects):
                if isinstance(obj, Actor) and obj.character_id not in characters:
                    raise Invalid(
                        f"Missing v2 character: {obj.character_id}",
                        scene_paths[scene.id],
                        f"/objects/{i}/character_id",
                    )
        return scenes, characters, clips

    def timeline_snapshot(
        self, name: str
    ) -> tuple[Project, dict[str, Scene], dict[str, Character], dict[str, Animation]]:
        """Read all shots under one revision and release the lock before rendering."""
        self.warning = None
        folder = self.directory(name)
        with self._lock():
            project = validate(Project, self._read(folder), META)
            return project, *self._check(folder, project)

    def animation(
        self, name: str, clip_id: str
    ) -> tuple[Project, Scene, dict[str, Character], Animation]:
        """Load a validated, revision-consistent snapshot before sampling or rendering."""
        project, scenes, characters, clips = self.timeline_snapshot(name)
        if clip_id not in clips:
            raise Invalid(f"Missing v2 animation: {clip_id}", META, "/animations")
        clip = clips[clip_id]
        return project, scenes[clip.scene_id], characters, clip

    def scene(
        self, name: str, scene_id: str
    ) -> tuple[Project, Scene, dict[str, Character]]:
        """Take a coherent project snapshot before materializing geometry."""
        self.warning = None
        folder = self.directory(name)
        with self._lock():
            p = validate(Project, self._read(folder), META)
            scenes, characters, _ = self._check(folder, p)
        if scene_id not in scenes:
            raise Invalid(f"Missing v2 scene: {scene_id}", META, "/scenes")
        return p, scenes[scene_id], characters

    def mesh(self, name: str, scene_id: str) -> dict:
        p, scene, characters = self.scene(name, scene_id)
        return {
            "project_id": p.project_id,
            "revision": p.revision,
            "scene_id": scene_id,
            "meshes": list(scene.meshes(characters)),
        }

    def add_definition(
        self, name: str, project_id: str, revision: int, kind: str, data: dict
    ) -> Project:
        """Register a fresh version-2 file with a revision-checked metadata update."""
        self.warning = None
        if kind not in ("scene", "character", "animation"):
            raise Invalid("Expected scene, character or animation", "stdin")
        item = definition(kind, data, "stdin")
        if isinstance(item, Definition):
            raise Invalid(
                "Adding a definition requires schema_version 2",
                "stdin",
                "/schema_version",
            )
        folder = self.directory(name)
        with self._lock():
            current = self._current(folder, project_id, revision)
            group = kind + "s"
            directory = "assets" if kind == "animation" else group
            relative = f"{directory}/{uuid4()}.json"
            target = inside(folder, relative)
            updated = current.model_copy(
                update={
                    group: [*getattr(current, group), relative],
                    "revision": revision + 1,
                }
            )
            with target.open("x", encoding="utf-8") as stream:
                try:
                    stream.write(
                        item.model_dump_json(
                            indent=None
                            if (isinstance(item, Scene) and item.models)
                            or (isinstance(item, Animation) and item.skeletal)
                            else 2
                        )
                        + "\n"
                    )
                    stream.flush()
                    os.fsync(stream.fileno())
                    self._write(folder, updated)
                except Exception:
                    target.unlink(missing_ok=True)
                    raise
            self._catalog(updated)
            return updated

    def _current(self, folder: Path, project_id: str, revision: int) -> Project:
        current = validate(Project, self._read(folder), META)
        if current.project_id != project_id or current.revision != revision:
            raise Conflict("Read project info again and reconcile changes")
        return current

    def _read(self, folder: Path) -> dict:
        if (folder / META).is_symlink():
            raise Invalid("Metadata cannot be a symlink", META)
        return decode((folder / META).read_text(encoding="utf-8"), META)

    def info(self, name: str) -> Project:
        """Read typed metadata even if external references need repair."""
        self.warning = None
        folder = self.directory(name)
        with self._lock():
            project = validate(Project, self._read(folder), META)
            if project.name != name:
                raise Invalid("Name must match directory", META, "/name")
            return project

    def load(self, name: str, *, refresh: bool = False) -> Project:
        """Check all references. Optionally rebuild the SQLite catalog entry."""
        self.warning = None
        folder = self.directory(name)
        with self._lock():
            p = validate(Project, self._read(folder), META)
            self._check(folder, p)
            if refresh:
                self._catalog(p)
            return p

    def _write(self, folder: Path, p: Project) -> None:
        self._check(folder, p)
        with tempfile.NamedTemporaryFile(
            dir=folder, delete=False, encoding="utf-8", mode="w"
        ) as temp:
            path = Path(temp.name)
            try:
                json.dump(p.model_dump(), temp, indent=2, ensure_ascii=False)
                temp.write("\n")
                temp.flush()
                os.fsync(temp.fileno())
                path.replace(folder / META)
            finally:
                path.unlink(missing_ok=True)

    def create(self, name: str) -> Project:
        """Publish a complete new directory without overwriting an existing project."""
        self.warning = None
        folder = self.directory(name)
        self.projects.mkdir(exist_ok=True)
        with self._lock():
            if folder.exists():
                raise FileExistsError(f"Project already exists: {name}")
            p = Project(
                schema_version=1,
                project_id=str(uuid4()),
                name=name,
                revision=1,
                title=name,
            )
            with tempfile.TemporaryDirectory(dir=self.projects) as staging:
                staged = Path(staging) / name
                staged.mkdir()
                for sub in DIRECTORIES:
                    (staged / sub).mkdir()
                self._write(staged, p)
                staged.rename(folder)
            self._catalog(p)
            return p

    def update(self, name: str, project_id: str, revision: int, patch: dict) -> Project:
        """Replace editable fields only if the caller still holds the current revision."""
        self.warning = None
        folder = self.directory(name)
        if not patch or patch.keys() - {"title", "config", *REFERENCES}:
            raise Invalid(
                "Provide editable fields only: title, config, scenes, characters, animations",
                "stdin",
            )
        with self._lock():
            data = self._current(folder, project_id, revision).model_dump()
            updated = validate(Project, data | patch | {"revision": revision + 1}, META)
            self._write(folder, updated)
            self._catalog(updated)
            return updated

"""Immutable entries published locally without a shared mutable index."""

import json
import os
from hashlib import sha256
from pathlib import Path
from stat import S_ISREG
from tempfile import NamedTemporaryFile

from kae.character import Character
from ..story import Kit
from kae.core.project import Conflict
from kae.core.validation import Invalid, decode, validate
from ..scene import Actor, ModelInstance, Scene
from ..scene.model import Model
from ..animation.sequence import Sequence
from .compiler import Action, Expression
from .sound import AudioProfile, SoundProfile, VoiceProfile

MODELS = {
    "kit": Kit,
    "scene": Scene,
    "sequence": Sequence,
    "model": Model,
    "character": Character,
    "action": Action,
    "expression": Expression,
    "voice": VoiceProfile,
    "sound": SoundProfile,
}
type Entry = (
    Scene
    | Kit
    | Character
    | Action
    | Expression
    | Model
    | Sequence
    | VoiceProfile
    | SoundProfile
)


def filename(identifier: str) -> str:
    return sha256(identifier.encode()).hexdigest() + ".json"


def canonical(item: Entry) -> bytes:
    return json.dumps(
        item.model_dump(mode="json"), sort_keys=True, allow_nan=False
    ).encode()


def describe(item: Entry) -> dict:
    result = {
        "id": item.id,
        "name": item.name,
        "schema_version": item.schema_version,
        "sha256": sha256(canonical(item)).hexdigest(),
    }

    if isinstance(item, Kit):
        result.update(
            characters=sorted(k for k, v in item.assets.items() if v.mouth),
            actions=sorted(item.actions),
            tags=sorted(item.assets),
        )
    if isinstance(item, Scene):
        result.update(
            objects=len(item.objects),
            characters=sorted(
                {o.character_id for o in item.objects if isinstance(o, Actor)}
            ),
            models=sorted(
                {o.model_id for o in item.objects if isinstance(o, ModelInstance)}
            ),
            studio=item.studio.model_dump() if item.studio else None,
        )
    if isinstance(item, Sequence):
        result.update(
            duration_frames=item.duration, actions=[s.action for s in item.segments]
        )
    if isinstance(item, AudioProfile):
        result.update(
            item.model_dump(mode="json", exclude={"id", "name", "schema_version"})
        )
    if isinstance(item, Model):
        geometry = item.geometry
        result.update(
            category=item.category,
            source=item.source,
            author=item.author,
            license=item.license,
            license_url=item.license_url,
            format=item.format,
            source_sha256=item.source_sha256,
            meshes=len(geometry.meshes),
            mesh_names=[mesh.name for mesh in geometry.meshes],
            bounds=[
                [
                    fn(v[i] for m in geometry.meshes for v in m.vertices)
                    for i in range(3)
                ]
                for fn in (min, max)
            ],
            vertices=sum(len(m.vertices) for m in geometry.meshes),
            triangles=sum(len(m.faces) for m in geometry.meshes),
            bones=geometry.bones,
            actions=geometry.actions,
            warnings=geometry.warnings,
        )
    return result


class Library:
    def __init__(self, root: Path, kind: str):
        self.root = root
        self.folder = root / "library" / kind
        self.model = MODELS[kind]
        if self.folder.parent.is_symlink() or self.folder.is_symlink():
            raise Invalid(
                "Unexpected library symlink", str(self.folder.relative_to(root))
            )

    def _read(self, path: Path) -> Entry:
        file = str(path.relative_to(self.root))
        if not S_ISREG(path.lstat().st_mode):
            raise Invalid("Expected a regular library file", file)
        try:
            data = decode(path.read_text(encoding="utf-8"), file)
        except UnicodeDecodeError as exc:
            raise Invalid(f"Expected UTF-8 text at byte {exc.start}", file) from exc
        item = validate(self.model, data, file)
        if filename(item.id) != path.name:
            raise Invalid("Entry ID does not match file", file, "/id")
        return item

    def get(self, identifier: str) -> Entry:
        try:
            return self._read(self.folder / filename(identifier))
        except FileNotFoundError as exc:
            raise FileNotFoundError(
                f"Unknown {self.folder.name}: {identifier}"
            ) from exc

    def entries(self) -> list[dict]:
        try:
            paths = [p for p in self.folder.iterdir() if p.suffix == ".json"]
        except FileNotFoundError:
            return []
        return sorted(
            (describe(self._read(path)) for path in paths),
            key=lambda entry: entry["id"],
        )

    def add(self, data: dict) -> dict:
        item = validate(self.model, data, "stdin")
        self.folder.mkdir(parents=True, exist_ok=True)
        target = self.folder / filename(item.id)
        with NamedTemporaryFile(dir=self.folder) as tmp:
            tmp.write(canonical(item))
            tmp.flush()
            try:
                os.link(tmp.name, target)
            except FileExistsError:
                if canonical(self._read(target)) != canonical(item):
                    raise Conflict(
                        f"Different content already exists for {item.id}"
                    ) from None
        return describe(item)

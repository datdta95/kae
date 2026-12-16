"""Publish a static or skinned mesh from a named kit without changing the library."""

from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from ..core.project import Conflict
from ..production import directory
from ..story import Kit
from .builder import build_character


def export_character(
    root: Path, kit: Kit, name: str, union: bool, *, skinned: bool = False
) -> dict:
    if name not in kit.assets or len(name) > 128:
        raise ValueError("Expected a kit asset name of at most 128 characters")
    if skinned and (union or len(kit.assets[name].parts) > 256):
        raise ValueError("Skin requires separate parts (maximum 256)")
    folder = directory(directory(root / "outputs") / "characters")
    dest = (
        folder
        / f"{kit.id}-{name}{'-union' if union else '-skinned' if skinned else ''}.glb"
    )
    payload = kit.assets[name].model_dump() | {
        "materials": [m.model_dump() for m in kit.materials]
    }
    with TemporaryDirectory(dir=folder) as tmp:
        data = build_character(payload, union=union)
        metadata = {}
        if skinned:
            from .skin import skin_glb
            from .presets import Performance

            clips = Performance(kit.assets[name]).tracks()
            data = skin_glb(
                data,
                clips,
                soft=kit.assets[name].soft,
                rest={part.id: part.transform for part in kit.assets[name].parts},
            )
            metadata = dict(clips=list(clips), bones=len(kit.assets[name].parts) + 1)
        path = Path(tmp) / "asset.glb"
        path.write_bytes(data)
        try:
            dest.hardlink_to(path)
        except FileExistsError as exc:
            raise Conflict(f"Character output exists: {dest.name}") from exc
    return dict(
        path=str(dest.relative_to(root)),
        sha256=sha256(data).hexdigest(),
        bytes=len(data),
        union=union,
        rigged=skinned,
        **metadata,
    )

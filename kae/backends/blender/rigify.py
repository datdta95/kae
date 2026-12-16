"""Publish animal metarigs from the local Blender Rigify add-on."""

import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

TEMPLATES = ("cat", "bird", "horse", "wolf", "shark")
DRIVER = Path(__file__).with_name("rigify_driver.py")


def export_rig(root: Path, template: str) -> dict:
    """Publish a complete .blend file for an allowlisted Rigify animal metarig."""
    if template not in TEMPLATES:
        raise ValueError(f"Expected a Rigify template: {', '.join(TEMPLATES)}")

    outputs = root / "outputs"
    folder = outputs / "characters"
    for directory in (outputs, folder):
        if directory.is_symlink():
            raise OSError(f"Unexpected link in Rigify output storage: {directory.name}")
        directory.mkdir(exist_ok=True)

    destination = folder / f"{template}-rig.blend"
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(f"Rigify output exists: {destination.name}")

    with TemporaryDirectory(dir=folder) as tmp:
        staged = Path(tmp)
        command = [
            "blender",
            "--background",
            "--factory-startup",
            "--disable-autoexec",
            "--offline-mode",
            "--python-exit-code",
            "1",
            "--python",
            str(DRIVER),
            "--",
            template,
        ]
        try:
            result = subprocess.run(
                command,
                cwd=staged,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                env=os.environ | {"BLENDER_USER_CONFIG": str(staged.resolve())},
                timeout=120,
            )
        except FileNotFoundError as exc:
            raise OSError("Blender executable was not found on PATH") from exc
        except subprocess.TimeoutExpired as exc:
            raise OSError("Rigify export timed out after 120 seconds") from exc
        error = staged / "error.txt"
        if error.is_file():
            raise OSError(error.read_text(encoding="utf-8")[:600])
        if result.returncode:
            raise OSError(f"Rigify export failed (Blender exit {result.returncode})")

        blend = staged / "metarig.blend"
        count = staged / "bone-count.txt"
        if not blend.is_file() or not count.is_file():
            raise OSError("Rigify did not export a metarig")
        with blend.open("rb") as stream:
            if stream.read(7) != b"BLENDER":
                raise OSError("Rigify did not export a Blender file")
        try:
            bone_count = int(count.read_text(encoding="ascii"))
        except ValueError as exc:
            raise OSError("Rigify did not report a valid bone count") from exc
        if bone_count < 1:
            raise OSError("Rigify exported a metarig without bones")
        try:
            destination.hardlink_to(blend)
        except FileExistsError as exc:
            raise FileExistsError(f"Rigify output exists: {destination.name}") from exc

    return {
        "path": str(destination.relative_to(root)),
        "template": template,
        "bone_count": bone_count,
    }

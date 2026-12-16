from pathlib import Path
from shutil import which
import subprocess

import pytest

from kae.backends.blender import rigify


def test_rigify_rejects_unknown_template_before_creating_outputs(
    tmp_path: Path,
) -> None:
    with pytest.raises(ValueError, match="Expected a Rigify template"):
        rigify.export_rig(tmp_path, "../cat")
    assert not (tmp_path / "outputs").exists()


def test_rigify_preserves_an_existing_output(tmp_path: Path) -> None:
    output = tmp_path / "outputs" / "characters" / "cat-rig.blend"
    output.parent.mkdir(parents=True)
    output.write_bytes(b"existing asset")
    with pytest.raises(FileExistsError, match="Rigify output exists"):
        rigify.export_rig(tmp_path, "cat")
    assert output.read_bytes() == b"existing asset"


def test_rigify_rejects_a_symlinked_output_directory(tmp_path: Path) -> None:
    target = tmp_path / "elsewhere"
    target.mkdir()
    (tmp_path / "outputs").symlink_to(target, target_is_directory=True)
    with pytest.raises(OSError, match="Unexpected link"):
        rigify.export_rig(tmp_path, "cat")
    assert not list(target.iterdir())


def test_rigify_reports_missing_blender(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PATH", "")
    with pytest.raises(OSError, match="Blender executable was not found"):
        rigify.export_rig(tmp_path, "cat")
    assert not list((tmp_path / "outputs" / "characters").iterdir())


@pytest.mark.skipif(which("blender") is None, reason="Blender is not installed")
@pytest.mark.parametrize("template", rigify.TEMPLATES)
def test_rigify_exports_an_animal_metarig(tmp_path: Path, template: str) -> None:
    try:
        receipt = rigify.export_rig(tmp_path, template)
    except OSError as exc:
        if "Rigify is unavailable" in str(exc):
            pytest.skip(str(exc))
        raise
    assert receipt["path"] == f"outputs/characters/{template}-rig.blend"
    assert receipt["template"] == template
    assert receipt["bone_count"] > 10
    check = (
        "import bpy\n"
        "rig, = bpy.context.scene.objects\n"
        "assert rig.type == 'ARMATURE'\n"
        f"assert len(rig.data.bones) == {receipt['bone_count']}\n"
        "assert any(b.name.startswith('spine') for b in rig.data.bones)\n"
    )
    result = subprocess.run(
        [
            "blender",
            "--background",
            "--factory-startup",
            "--disable-autoexec",
            "--offline-mode",
            str(tmp_path / receipt["path"]),
            "--python-exit-code",
            "1",
            "--python-expr",
            check,
        ],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, result.stdout + result.stderr

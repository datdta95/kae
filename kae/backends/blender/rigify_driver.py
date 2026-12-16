"""Run only inside Blender to create a Rigify metarig in an empty scene."""

from pathlib import Path
import sys

import addon_utils
import bpy


def export_metarig(template: str) -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if addon_utils.enable("rigify", default_set=True) is None:
        raise RuntimeError("Rigify is unavailable. Use Blender with the Rigify add-on.")

    add_metarig = getattr(bpy.ops.object, f"armature_{template}_metarig_add")
    try:
        result = add_metarig()
    except AttributeError as exc:
        raise RuntimeError(f"Rigify does not provide the {template!r} metarig") from exc
    rig = bpy.context.active_object
    if (
        result != {"FINISHED"}
        or rig is None
        or rig.type != "ARMATURE"
        or not rig.data.bones
    ):
        raise RuntimeError(f"Rigify could not create the {template!r} metarig")
    path = Path.cwd() / "metarig.blend"
    if bpy.ops.wm.save_as_mainfile(filepath=str(path), compress=False) != {"FINISHED"}:
        raise RuntimeError("Blender could not save the metarig")
    Path("bone-count.txt").write_text(str(len(rig.data.bones)), encoding="ascii")


if __name__ == "__main__":
    try:
        export_metarig(sys.argv[sys.argv.index("--") + 1])
    except RuntimeError as exc:
        Path("error.txt").write_text(str(exc), encoding="utf-8")
        raise

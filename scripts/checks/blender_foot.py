"""Measure ankle drift in metres over the first stance of the bundled walk."""

from pathlib import Path
from runpy import run_path

from mathutils import Vector

root = Path(__file__).resolve().parents[2]
drivers = root / "kae/backends/blender"
motion = run_path(str(drivers / "motion.py"))
foot = run_path(str(drivers / "foot.py"))
load = run_path(str(drivers / "importer.py"))["_load"]
for model in ("mage", "rogue"):
    load(root / "examples" / f"{model}.glb")
    arm = motion["_rig"]()
    action, slot, _ = motion["_select_action"](arm, "Walking_A")
    motion["_bind_action"](arm, action, slot)
    state = foot["init"](arm)
    ankle = arm.pose.bones["foot.l"]
    before = []
    after = []
    for i in range(12):
        walk = Vector((0, -0.031 * i, 0))
        foot["reset"](state)
        motion["_seek"](i)
        before.append((arm.matrix_world @ ankle.head + walk).xy)
        foot["plant"](state, arm, walk)
        after.append((arm.matrix_world @ ankle.head + walk).xy)
    raw = max((v - before[0]).length for v in before)
    planted = max((v - after[0]).length for v in after)
    print(model, "maximum horizontal ankle drift, metres", raw, planted)
    assert planted < 0.001 and raw > 0.05

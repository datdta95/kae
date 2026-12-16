"""Optional planted ankles for biped rigs, evaluated only inside Blender."""

import bpy
from mathutils import Vector


def init(arm):
    """Add Blender IK targets at the ankles and preserve authored foot orientation."""
    legs = []
    for side in (".l", ".r"):
        upper, lower, foot = (
            arm.pose.bones.get(part + side) for part in ("upperleg", "lowerleg", "foot")
        )
        if not (
            upper and lower and foot and foot.parent == lower and lower.parent == upper
        ):
            raise ValueError(
                "plant needs upperleg, lowerleg and foot chains with .l/.r suffixes"
            )
        length = (arm.matrix_world.to_3x3() @ upper.bone.vector).length + (
            arm.matrix_world.to_3x3() @ lower.bone.vector
        ).length
        if (
            length < 1e-6
            or (lower.bone.tail_local - foot.bone.head_local).length
            > lower.bone.length * 0.01
        ):
            raise ValueError("plant needs contiguous lower legs and ankles")
        target = bpy.data.objects.new("KAE ankle" + side, None)
        bpy.context.scene.collection.objects.link(target)
        ik = lower.constraints.new("IK")
        ik.target = target
        ik.chain_count = 2
        ik.use_stretch = False
        ik.influence = 0.0
        orientation = foot.constraints.new("COPY_ROTATION")
        orientation.target = target
        orientation.influence = 0.0
        rest = (arm.matrix_world @ foot.bone.head_local).z
        legs.append(
            dict(
                foot=foot,
                target=target,
                ik=ik,
                orientation=orientation,
                length=length,
                rest=rest,
                anchor=None,
            )
        )
    return legs


def reset(state):
    """Disable the preceding sample's constraints before reading the next pose."""
    for leg in state:
        leg["ik"].influence = leg["orientation"].influence = 0.0
    bpy.context.view_layer.update()


def plant(state, arm, displacement):
    """Hold the horizontal contact point during stance, fading out on lift."""
    offset = Vector(displacement)
    for leg in state:
        matrix = arm.matrix_world @ leg["foot"].matrix
        ankle = matrix.translation
        lift = (ankle.z - leg["rest"]) / leg["length"]
        if lift >= 0.14:
            leg["anchor"] = None
            continue
        if leg["anchor"] is None:
            if lift > 0.045:
                continue
            leg["anchor"] = ankle + offset
        correction = leg["anchor"] - (ankle + offset)
        correction.z = 0.0
        limit = leg["length"] * 0.22
        if correction.length > limit:
            correction.length = limit
            leg["anchor"] = ankle + offset + correction
        weight = max(0.0, min(1.0, (0.14 - lift) / 0.095))
        matrix.translation = ankle + correction * (weight * weight * (3 - 2 * weight))
        leg["target"].matrix_world = matrix
        if correction.length > 1e-6:
            leg["ik"].influence = leg["orientation"].influence = 1.0
    bpy.context.view_layer.update()

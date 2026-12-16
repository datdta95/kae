"""Build a rigid FK skeleton in character-local metres from the neutral DNA."""

from dataclasses import asdict
from struct import pack, unpack

from ..character import Character


def rig(character: Character) -> tuple[dict, list[dict]]:
    """Return rest bones and rigid parts. All rest coordinates are absolute."""
    appearance = {p.id: asdict(p) for p in character.appearance()}
    identifiers = set(appearance)

    def generated(name: str) -> str:
        while name in identifiers:
            name = "_" + name
        identifiers.add(name)
        return name

    attachments = {a.id: a.attachment for a in character.accessories}
    bones = {}
    parts = []
    for name in ("torso", "head"):
        x, y, z = appearance[name]["position"]
        half = appearance[name]["size"][2] / 2
        bones[name] = {
            "start": [x, y, z - half],
            "end": [x, y, z + half],
            "parent": "torso" if name == "head" else None,
        }
    for side in ("left", "right"):
        for limb, lower in (("arm", "forearm"), ("leg", "shin")):
            upper = f"{side}_{limb}"
            distal = f"{side}_{lower}"
            part = appearance.pop(upper)
            x, y, z = part["position"]
            w, d, h = part["size"]
            top = [x, y, z + h / 2]
            middle = [x, y, z]
            end = [x, y, z - h / 2]
            bones[upper] = {
                "start": top,
                "end": middle,
                "parent": "torso" if limb == "arm" else None,
            }
            bones[distal] = {"start": middle, "end": end, "parent": upper}
            for joint, centre in ((upper, z + h / 4), (distal, z - h / 4)):
                parts.append(
                    part
                    | {
                        "id": upper if joint == upper else generated(joint),
                        "bone": joint,
                        "position": [x, y, centre],
                        "size": [w, d, h / 2],
                    }
                )
            if limb == "arm":
                # A torso-mounted socket overlaps both the trunk and the rotating shoulder.
                socket = [x - w * 0.32 * (1 if x > 0 else -1), y, top[2] - w * 0.28]
                parts.append(
                    part
                    | {
                        "primitive": "sphere",
                        "id": generated(f"{upper}_socket"),
                        "bone": "torso",
                        "position": socket,
                        "size": [w * 1.52, d * 1.1, w * 1.45],
                        "color": appearance["torso"]["color"],
                    }
                )
            # Rounded hinges cover the joint when the lower segment bends.
            for hinge, point in (("top", top), ("middle", middle)):
                parts.append(
                    part
                    | {
                        "primitive": "sphere",
                        "id": generated(f"{upper}_{hinge}"),
                        "bone": upper,
                        "position": point,
                        "size": [w, d, w],
                    }
                )
    for name, part in appearance.items():
        if name in attachments:
            bone = attachments[name]
            if bone in ("left_eye", "right_eye"):
                part["blink_origin"] = appearance[bone]["position"][2]
                bone = "head"
        else:
            bone = "torso" if name == "torso" else "head"
            if name.endswith(("_eye", "_iris")):
                part["blink_origin"] = part["position"][2]
            if name == "mouth":
                part["smile"] = True
        parts.append(part | {"bone": bone})
    # Blender stores bone coordinates as single-precision floats. Tiny bones
    # may disappear on leaving edit mode even when the source DNA is valid.
    for name, spec in bones.items():
        z0, z1 = unpack("ff", pack("ff", spec["start"][2], spec["end"][2]))
        if abs(z1 - z0) < 1e-5:
            raise ValueError(
                f"Character {character.id}: {name} must span at least 0.00001 m in the rig"
            )
    return bones, parts

"""Retargeted action sequences and their portable bake metadata."""

from array import array
import json
from pathlib import Path
import shutil
import struct
import subprocess

import pytest
from pydantic import ValidationError

from kae.animation import Animation
from kae.animation.sequence import Sequence
from kae.animation.skeletal import SkeletalTrack, pack
from kae.library.importer import DRIVER as IMPORT_DRIVER, convert
from kae.library.motion import Binding, MotionPlan, compile_motion
from kae.library.store import Library
from kae.scene import Scene
from kae.scene.model import ImportRequest

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
DRIVER = IMPORT_DRIVER.with_name("motion.py")


def test_donor_sequence_binding_uses_per_segment_loops() -> None:
    data = {
        "object_id": "friend",
        "file": "rogue.glb",
        "sequence": "entrance",
        "donor_id": "mage",
        "donor_file": "mage.glb",
        "mapping": {"head": "Skull"},
    }
    binding = Binding.model_validate(data)
    assert binding.sequence == "entrance" and binding.donor_id == "mage"
    for update in ({"loop": True}, {"donor_file": None}, {"action": "Idle"}):
        with pytest.raises(ValidationError):
            Binding.model_validate(data | update)


@pytest.mark.skipif(not shutil.which("blender"), reason="Blender integration")
def test_retarget_ignores_unanimated_alias_outside_active_hierarchy(
    tmp_path: Path,
) -> None:
    probe = tmp_path / "check_mapping.py"
    probe.write_text(
        """
from dataclasses import replace
from runpy import run_path
import sys
from types import SimpleNamespace

driver = run_path(sys.argv[-1])
resolve = driver["_retarget_map"]
request = driver["Request"]("Idle", 2, 24, False, {})
donor = driver["Donor"]({"hips": None, "chest": "hips", "arm.l": "chest"}, {}, {"chest"}, [])

def rig(parents):
    bones = {}
    for name, parent in parents.items():
        bones[name] = SimpleNamespace(name=name, parent=bones.get(parent))
    return SimpleNamespace(data=SimpleNamespace(bones=list(bones.values())))

target = rig({"hips": None, "chest": "hips", "upperarm.l": "hips"})
assert resolve(request, donor, target) == {"hips": "hips", "chest": "chest"}

for active_request, active_donor in [
    (request, replace(donor, rotating={"arm.l"})),
    (replace(request, mapping={"hips":"hips", "chest":"chest", "arm.l":"upperarm.l"}), donor),
]:
    try:
        resolve(active_request, active_donor, target)
    except ValueError as exc:
        assert "Incompatible mapped bone ancestry" in str(exc)
    else:
        raise AssertionError("Invalid relevant ancestry was accepted")

donor = replace(donor, parents={"hips": None, "chest": "hips", "forearm.l": "chest", "hand.l": "forearm.l"}, rotating={"hand.l"})
target = rig({"hips": None, "chest": "hips", "lowerarm.l": "chest", "hand.l": "lowerarm.l"})
assert resolve(request, donor, target)["forearm.l"] == "lowerarm.l"
""",
        encoding="utf-8",
    )
    result = subprocess.run(
        [
            "blender",
            "-b",
            "--factory-startup",
            "--disable-autoexec",
            "--offline-mode",
            "--python-exit-code",
            "1",
            "-P",
            str(probe),
            "--",
            str(DRIVER),
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def _sequence() -> Sequence:
    return Sequence.model_validate(
        {
            "schema_version": 1,
            "id": "entrance",
            "name": "Entrance",
            "segments": [
                {"action": "Walking_A", "count": 8, "loop": True},
                {"action": "Idle", "count": 6, "blend": 3},
                {"action": "Cheer", "count": 8, "blend": 2},
            ],
        }
    )


def test_resolved_mapping_matches_baked_targets_and_authored_map() -> None:
    sequence = _sequence()
    donor = json.loads((EXAMPLES / "mage.json").read_text(encoding="utf-8"))
    donor.pop("file")
    digest = donor.pop("sha256")
    data = {
        "object_id": "friend",
        "model_sha256": "0" * 64,
        "geometry_sha256": "1" * 64,
        "action": "Walking_A",
        "start_frame": 1,
        "loop": False,
        "sequence": sequence,
        "donor": donor,
        "donor_sha256": digest,
        "mapping": {"head": "Skull"},
        "resolved_mapping": {"head": "Skull"},
        "mapped_bones": ["Skull"],
        "warnings": [],
        "counts": {"body": 3},
        "frames": [{"body": pack(array("f", [0] * 9))}] * sequence.duration,
    }
    track = SkeletalTrack.model_validate(data)
    assert track.summary(6)["transition"] == {"from": "Walking_A", "weight": 0.15625}
    legacy = data.copy()
    legacy.pop("resolved_mapping")
    assert SkeletalTrack.model_validate(legacy).resolved_mapping == {}
    for update in (
        {"mapped_bones": ["Spine"]},
        {"resolved_mapping": {"other": "Skull"}},
        {"resolved_mapping": {"head": "Skull", "neck": "Skull"}},
        {"donor": None, "donor_sha256": None},
    ):
        with pytest.raises(ValidationError):
            SkeletalTrack.model_validate(data | update)


def _rename_nodes(source: Path, destination: Path, names: dict[str, str]) -> None:
    """Create a fixture with the same GLB geometry and different authored bone names."""
    data = source.read_bytes()
    length, kind = struct.unpack_from("<I4s", data, 12)
    assert kind == b"JSON"
    manifest = json.loads(data[20 : 20 + length])
    for node in manifest["nodes"]:
        if node.get("name") in names:
            node["name"] = names[node["name"]]
    payload = json.dumps(manifest, separators=(",", ":")).encode()
    payload += b" " * (-len(payload) % 4)
    binary = data[20 + length :]
    header = struct.pack(
        "<4sIII4s", b"glTF", 2, 20 + len(payload) + len(binary), len(payload), b"JSON"
    )
    destination.write_bytes(header + payload + binary)


@pytest.mark.skipif(not shutil.which("blender"), reason="Blender integration")
def test_live_donor_sequence_blends_onto_aliased_rogue(tmp_path: Path) -> None:
    aliases = {"upperarm.l": "LeftUpperArm", "hips": "Pelvis"}
    _rename_nodes(EXAMPLES / "rogue.glb", tmp_path / "rogue.glb", aliases)
    shutil.copyfile(EXAMPLES / "mage.glb", tmp_path / "mage.glb")
    models = {}
    for identifier in ("mage", "rogue"):
        manifest = json.loads(
            (EXAMPLES / f"{identifier}.json").read_text(encoding="utf-8")
        )
        models[identifier] = convert(
            tmp_path,
            ImportRequest.model_validate(
                manifest | {"file": f"{identifier}.glb", "sha256": None}
            ),
        )
    assert set(aliases.values()).issubset(models["rogue"].geometry.bones)
    Library(tmp_path, "model").add(models["mage"].model_dump(mode="json"))
    sequence = _sequence()
    Library(tmp_path, "sequence").add(sequence.model_dump(mode="json"))
    scene = Scene.model_validate(
        {
            "schema_version": 2,
            "id": "room",
            "name": "Room",
            "models": {"rogue": models["rogue"]},
            "objects": [{"kind": "model", "id": "friend", "model_id": "rogue"}],
        }
    )
    plan = MotionPlan.model_validate(
        {
            "schema_version": 1,
            "id": "arrival",
            "name": "Arrival",
            "scene_id": "room",
            "duration_frames": sequence.duration + 1,
            "bindings": [
                {
                    "object_id": "friend",
                    "file": "rogue.glb",
                    "sequence": "entrance",
                    "donor_id": "mage",
                    "donor_file": "mage.glb",
                    "start_frame": 2,
                }
            ],
        }
    )

    clip = compile_motion(tmp_path, scene, plan)
    (baked,) = clip.skeletal
    assert baked.donor is not None and baked.donor.id == "mage"
    assert baked.donor_sha256 == models["mage"].source_sha256
    assert not baked.mapping
    assert {old: baked.resolved_mapping[old] for old in aliases} == aliases
    assert baked.mapped_bones == sorted(baked.resolved_mapping.values())
    assert len(baked.resolved_mapping) == 41
    assert any("aliases" in warning for warning in baked.warnings)
    assert baked.summary(1)["sample"] == 0
    assert baked.summary(7)["transition"] == {"from": "Walking_A", "weight": 0.15625}
    assert baked.summary(7)["action"] == "Idle"
    assert "transition" not in baked.summary(10)
    assert baked.summary(7)["sha256"] != baked.summary(8)["sha256"]
    assert baked.summary(plan.duration_frames)["action"] == "Cheer"
    serialized = clip.model_dump_json()

    (tmp_path / "library").rename(tmp_path / "offline")
    for name in models:
        (tmp_path / f"{name}.glb").unlink()
    restored = Animation.model_validate_json(serialized)
    restored.validate_scene(scene)
    assert restored.skeletal[0].summary(7) == baked.summary(7)

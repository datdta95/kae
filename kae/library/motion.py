"""Resolve pinned input files and bake short rig actions into portable clips."""

from array import array
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from pydantic import Field, model_validator

from ..animation import Animation, Track
from ..animation.sequence import Sequence
from ..animation.skeletal import MAX_POINTS, SkeletalTrack, geometry_digest, pack
from ..core.validation import Text, Version, decode
from ..scene import ModelInstance, Scene
from ..scene.geometry import Data
from ..scene.model import ImportRequest, Model, Provenance
from .importer import DRIVER, read_source
from .store import Library


class Binding(Data):
    object_id: Text
    file: Text
    action: Text | None = None
    sequence: Text | None = None
    ground: bool = False
    plant: bool = False
    loop: bool = False
    start_frame: int = Field(default=1, ge=1)
    donor_id: Text | None = None
    donor_file: Text | None = None
    mapping: dict[Text, Text] = Field(default_factory=dict)

    @model_validator(mode="after")
    def check_donor(self) -> "Binding":
        if (self.action is None) == (self.sequence is None):
            raise ValueError("Select exactly one action or sequence")
        if self.sequence and self.loop:
            raise ValueError("Use per-segment loops for sequences")
        if (self.donor_id is None) != (self.donor_file is None) or (
            self.mapping and not self.donor_id
        ):
            raise ValueError("Retargeting requires donor_id and donor_file")
        if len(set(self.mapping.values())) != len(self.mapping):
            raise ValueError("Mapping must be one-to-one")
        return self


class MotionPlan(Data):
    schema_version: Version
    id: Text
    name: Text
    scene_id: Text
    fps: int = Field(default=24, ge=1, le=60)
    duration_frames: int = Field(ge=1, le=1200)
    tracks: list[Track] = Field(default_factory=list)
    bindings: list[Binding] = Field(min_length=1)

    @model_validator(mode="after")
    def check_time(self) -> "MotionPlan":
        if self.duration_frames > 20 * self.fps or any(
            b.start_frame > self.duration_frames for b in self.bindings
        ):
            raise ValueError("Check start frames and 20 second limit")
        if len({b.object_id for b in self.bindings}) != len(self.bindings):
            raise ValueError("Only one binding per model instance")
        return self


def provenance(model: Model) -> Provenance:
    return Provenance(**{key: getattr(model, key) for key in Provenance.model_fields})


def stage_source(root: Path, folder: Path, stem: str, model: Model, file: str) -> None:
    request = ImportRequest(
        **provenance(model).model_dump(), file=file, sha256=model.source_sha256
    )
    ext, data, _ = read_source(root, request)
    if ext != "." + model.format:
        raise ValueError("Source format mismatch")
    (folder / (stem + ext)).write_bytes(data)


def displacements(clip: Animation, obj: ModelInstance, start: int) -> list[list[float]]:
    """Express a horizontal translation path in the original model basis."""
    track = next((t for t in clip.tracks if t.object_id == obj.id), None)
    if track is None:
        if any(obj.transform.rotation_deg[:2]):
            raise ValueError("Foot planting expects an upright model")
        return []
    first = track._sample(start)
    if any(first.rotation_deg[:2]):
        raise ValueError("Foot planting expects an upright model")
    basis = []
    for i in (0, 1):
        point = [0.0, 0.0, 0.0]
        point[i] = 1.0
        unit = first.model_copy(
            update={"position": [0.0, 0.0, 0.0], "scale": [1.0, 1.0, 1.0]}
        )
        basis.append(unit.apply(point))
    path = []
    for frame in range(start, clip.duration_frames + 1):
        t = track._sample(frame)
        if (
            t.rotation_deg != first.rotation_deg
            or t.scale != first.scale
            or t.position[2] != first.position[2]
        ):
            raise ValueError("Foot planting requires fixed scale, rotation and height")
        delta = [a - b for a, b in zip(t.position, first.position, strict=True)]
        path.append(
            [
                sum(x * y for x, y in zip(axis, delta, strict=True)) / first.scale[i]
                for i, axis in enumerate(basis)
            ]
            + [0.0]
        )
    return path


def bake(
    root: Path,
    obj: ModelInstance,
    model: Model,
    donor: Model | None,
    binding: Binding,
    count: int,
    fps: int,
    sequence: Sequence | None,
    path: list[list[float]],
) -> SkeletalTrack:
    with TemporaryDirectory(prefix="kae-motion-") as tmp:
        folder = Path(tmp)
        stage_source(root, folder, "source", model, binding.file)
        if donor is not None:
            stage_source(root, folder, "donor", donor, binding.donor_file)
        first = sequence.segments[0].action if sequence else binding.action
        request = {
            "action": first,
            "loop": binding.loop,
            "mapping": binding.mapping,
            "frames": count,
            "fps": fps,
        }
        if sequence:
            request["segments"] = sequence.schedule()
        if binding.ground:
            request["ground"] = True
            request["hidden"] = obj.hide_meshes
        if binding.plant:
            request.update(plant=True, displacements=path)
        (folder / "request.json").write_text(json.dumps(request), encoding="utf-8")
        cmd = [
            "blender",
            "-b",
            "--factory-startup",
            "--disable-autoexec",
            "--offline-mode",
            "--threads",
            "2",
            "--python-exit-code",
            "1",
            "-P",
            str(DRIVER.with_name("motion.py")),
            "--",
            tmp,
        ]
        try:
            result = subprocess.run(
                cmd,
                cwd=folder,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=180,
            )
        except subprocess.TimeoutExpired as exc:
            raise OSError("Motion sampling timed out") from exc
        if (folder / "error.txt").is_file():
            raise ValueError((folder / "error.txt").read_text(encoding="utf-8")[:500])
        output = folder / "motion.json"
        if result.returncode or not output.is_file():
            raise OSError(f"Blender motion sampling failed (exit {result.returncode})")
        data = decode(output.read_text(encoding="utf-8"), "motion.json")
        counts = {m.name: len(m.vertices) for m in obj.visible(model)}
        if len(data["frames"]) != count:
            raise ValueError("Blender returned an incomplete motion sequence")
        frames = []
        for sample in data["frames"]:
            frame = {}
            for name, n in counts.items():
                coords = sample.get(name, [])
                if len(coords) != n or any(len(v) != 3 for v in coords):
                    raise ValueError(f"Mesh topology mismatch for {name}")
                frame[name] = pack(array("f", (c for v in coords for c in v)))
            frames.append(frame)
        return SkeletalTrack(
            object_id=obj.id,
            model_sha256=model.source_sha256,
            geometry_sha256=geometry_digest(obj.visible(model)),
            action=first,
            sequence=sequence,
            ground=binding.ground,
            plant=binding.plant,
            loop=binding.loop,
            start_frame=binding.start_frame,
            donor=provenance(donor) if donor else None,
            donor_sha256=donor.source_sha256 if donor else None,
            mapping=binding.mapping,
            resolved_mapping=data["resolved_mapping"],
            mapped_bones=data["mapped_bones"],
            warnings=data["warnings"],
            counts=counts,
            frames=frames,
        )


def compile_motion(root: Path, scene: Scene, plan: MotionPlan) -> Animation:
    clip = Animation(
        schema_version=2,
        id=plan.id,
        name=plan.name,
        scene_id=plan.scene_id,
        duration_frames=plan.duration_frames,
        fps=plan.fps,
        tracks=plan.tracks,
    )
    clip.validate_scene(scene)
    targets = {obj.id: obj for obj in scene.objects if isinstance(obj, ModelInstance)}
    jobs = []
    total = 0
    for b in plan.bindings:
        obj = targets.get(b.object_id)
        if not obj:
            raise ValueError(f"Unknown model instance: {b.object_id}")
        model = scene.models[obj.model_id]
        donor = None
        if b.donor_id:
            donor = scene.models.get(b.donor_id) or Library(root, "model").get(
                b.donor_id
            )
        source = (donor or model).geometry
        sequence = Library(root, "sequence").get(b.sequence) if b.sequence else None
        actions = [s.action for s in sequence.segments] if sequence else [b.action]
        missing = [a for a in actions if a not in source.actions]
        if not model.geometry.bones or missing:
            raise ValueError(
                f"Missing rig or unknown action {missing!r} for {b.object_id}"
            )
        if not b.mapping.keys() <= set(source.bones) or not set(
            b.mapping.values()
        ) <= set(model.geometry.bones):
            raise ValueError("Unknown source or target bone")
        count = plan.duration_frames - b.start_frame + 1
        if sequence and count != sequence.duration:
            raise ValueError(
                f"Sequence {sequence.id} has {sequence.duration} frames, binding has {count}"
            )
        path = displacements(clip, obj, b.start_frame) if b.plant else []
        total += count * sum(len(m.vertices) for m in model.geometry.meshes)
        if total > MAX_POINTS:
            raise ValueError(
                f"Motion exceeds {MAX_POINTS} vertex samples. Shorten the clip or reduce fps"
            )
        jobs.append((root, obj, model, donor, b, count, plan.fps, sequence, path))
    with ThreadPoolExecutor(max_workers=2) as workers:
        tasks = [workers.submit(bake, *args) for args in jobs]
        clip.skeletal = [task.result() for task in tasks]
    clip.validate_scene(scene)
    return clip

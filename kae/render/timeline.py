"""Assemble short 24 fps films from one immutable project snapshot."""

from array import array
from math import sqrt
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal
import wave

from pydantic import Field, model_validator

from ..animation.skeletal import MAX_POINTS
from ..core.project import ProjectManager
from ..core.config import load_config
from ..core.validation import Text, Version
from ..scene.geometry import Data, Vector
from ..scene.model import Digest
from ..scene import Actor, ModelInstance, Solid, Scene
from .movie import MovieRequest, standalone_movie, FPS
from .physics import Body, apply_physics


class Window(Data):
    start_frame: int = Field(default=1, ge=1, le=480)
    end_frame: int = Field(ge=1, le=480)

    @model_validator(mode="after")
    def ordered(self) -> "Window":
        if self.end_frame < self.start_frame:
            raise ValueError("Reversed frame range")
        return self


class Interaction(Window):
    actor: Text
    target: Text
    kind: Literal["left_hand", "right_hand", "look"]
    offset: Vector = Field(default_factory=lambda: [0.0, 0.0, 0.0])


class Shot(Data):
    clip: Text
    movie: MovieRequest
    first: int = Field(default=1, ge=1, le=480)
    count: int = Field(ge=1, le=480)
    bodies: list[Body] = Field(default_factory=list, max_length=16)
    interactions: list[Interaction] = Field(default_factory=list, max_length=64)


class MouthKey(Data):
    frame: int = Field(ge=1, le=480)
    shape: Literal["closed", "open", "round", "wide"]


class Phoneme(Data):
    ms: int = Field(ge=0, le=120000)
    phone: Text = Field(max_length=32)


class Speech(Window):
    actor: Text
    language: Literal["vi", "en"]
    text: Text
    smooth_levels: bool = False
    phonemes: list[Phoneme] = Field(default_factory=list, max_length=4096)
    keys: list[MouthKey] = Field(default_factory=list, max_length=480)


class Cue(Data):
    file: Text
    sha256: Digest | None = None
    start_frame: int = Field(default=1, ge=1, le=480)
    gain: float = Field(default=1, ge=0, le=4)
    loop: bool = False
    speech: Speech | None = None


class Timeline(Data):
    schema_version: Version
    shots: list[Shot] = Field(min_length=1, max_length=24)
    audio: list[Cue] = Field(default_factory=list, max_length=32)

    @property
    def frames(self) -> int:
        return sum(s.count for s in self.shots)

    @model_validator(mode="after")
    def timing(self) -> "Timeline":
        if self.frames > 20 * FPS:
            raise ValueError("Timeline exceeds 20 seconds")
        occupied = set()
        for cue in self.audio:
            if cue.start_frame > self.frames:
                raise ValueError("Audio starts after final frame")
            if speech := cue.speech:
                if (
                    cue.loop
                    or not cue.gain
                    or not cue.start_frame
                    <= speech.start_frame
                    <= speech.end_frame
                    <= self.frames
                ):
                    raise ValueError("Invalid speech window, loop or gain")
                if any(
                    a.ms > b.ms for a, b in zip(speech.phonemes, speech.phonemes[1:])
                ):
                    raise ValueError("Phoneme times must be nondecreasing")
                last = speech.start_frame - 1
                for key in speech.keys:
                    if not last < key.frame <= speech.end_frame:
                        raise ValueError(
                            "Mouth keys must increase within speech window"
                        )
                    last = key.frame
                for i in range(speech.start_frame, speech.end_frame + 1):
                    pair = (speech.actor, i)
                    if pair in occupied:
                        raise ValueError("Overlapping speech for one actor")
                    occupied.add(pair)
        return self


def interactions(shot: Shot, scene: Scene, frames: list[dict]) -> None:
    objects = {o.id: o for o in scene.objects}
    for event in shot.interactions:
        if (
            event.end_frame > len(frames)
            or event.actor == event.target
            or event.target not in objects
        ):
            raise ValueError("Invalid interaction target or time")
        look = event.kind == "look"
        if not look and not isinstance(objects[event.target], (Solid, ModelInstance)):
            raise ValueError("Hands can only move solids or models")
        for i, frame in enumerate(frames[event.start_frame - 1 : event.end_frame]):
            if event.actor not in frame["poses"]:
                raise ValueError("Interaction requires an actor with a pose track")
            events = frame.setdefault("interactions", [])
            for previous in events:
                if (
                    previous["actor"] == event.actor and previous["kind"] == event.kind
                ) or (
                    not look
                    and previous["kind"] != "look"
                    and previous["target"] == event.target
                ):
                    raise ValueError("Conflicting interactions")
            sample = event.model_dump(exclude={"start_frame", "end_frame"})
            if look:
                length = event.end_frame - event.start_frame + 1
                ramp = min(4, (length + 1) // 2)
                t = min(1.0, (i + 1) / ramp, (length - i) / ramp)
                sample["weight"] = t * t * (3 - 2 * t)
            events.append(sample)


def assemble(
    manager: ProjectManager, name: str, plan: Timeline, *, archive=None
) -> tuple[dict, list[dict]]:
    project, scenes, actors, clips = manager.timeline_snapshot(name)
    report = dict(
        project_id=project.project_id,
        revision=project.revision,
        frames=plan.frames,
        fps=FPS,
        shots=[],
    )
    packets = []
    total = points = 0
    seed = (
        load_config(manager.root, project.config).seed
        if any(shot.movie.cycles for shot in plan.shots)
        else 0
    )
    for shot in plan.shots:
        if shot.clip not in clips:
            raise ValueError(f"Unknown clip {shot.clip}")
        clip = clips[shot.clip]
        scene = scenes[clip.scene_id]
        data = standalone_movie(scene, actors, clip, shot.movie, seed)
        frames = data["frames"][shot.first - 1 : shot.first - 1 + shot.count]
        if len(frames) != shot.count:
            raise ValueError("Shot exceeds available output frames")
        points += sum(
            len(encoded) // 16
            for f in frames
            for meshes in f.get("deformations", {}).values()
            for encoded in meshes.values()
        )
        if points > MAX_POINTS:
            raise ValueError("Timeline exceeds the vertex sample budget")
        for cue in plan.audio:
            speech = cue.speech
            if (
                not speech
                or speech.end_frame <= total
                or speech.start_frame > total + shot.count
            ):
                continue
            actor = next(
                (
                    o
                    for o in scene.objects
                    if isinstance(o, Actor) and o.id == speech.actor
                ),
                None,
            )
            if (
                actor is None
                or actors[actor.character_id].facial_features.mouth_width is None
            ):
                raise ValueError(f"Missing actor or mouth for {speech.actor}")
        data["frames"] = frames
        interactions(shot, scene, frames)
        if shot.bodies:
            apply_physics(scene, frames, shot.bodies)
        report["shots"].append(
            dict(
                scene=scene.id,
                clip=clip.id,
                start_frame=total + 1,
                end_frame=total + len(frames),
            )
        )
        for f in frames:
            total += 1
            f["number"] = total
        packets.append(data)
    if archive is not None:
        archive.project(project, scenes, actors, clips, plan)
    return report, packets


def envelope(path: Path) -> list[float]:
    """One RMS value per output frame from an isolated speech stem."""
    levels = []
    with wave.open(str(path), "rb") as stream:
        while chunk := stream.readframes(2000):
            values = array("h", chunk)
            levels.append(sqrt(sum(v * v for v in values) / len(values)))
    peak = max(max(levels, default=0) * 0.65, 256)
    return [min(1.0, max(0.0, (level - 80) / peak)) for level in levels]


def articulation(symbol: str, level: float) -> tuple[float, float]:
    """Map eSpeak mnemonic groups to opening and lip rounding."""
    sound = symbol.lstrip("'%,")
    if sound.startswith("_") or sound in {"m", "b", "p", "m:"}:
        return 0.0, 0.0
    if sound.startswith(("o", "O", "u", "U", "w", "Q")):
        return 0.78 * level, min(1.0, level * 1.8)
    if sound.startswith(("i", "I", "e", "j")):
        return 0.42 * level, 0.0
    if sound.startswith(("a", "A", "V", "3", "@", "E")):
        return min(1.0, level * 1.25), 0.0
    return 0.35 * level, 0.0


def lips(
    frames: list[dict], speech: Speech, levels: list[float], cue_start: int = 1
) -> None:
    shapes = {
        "closed": (0.0, 0.0),
        "round": (0.72, 1.0),
        "open": (0.95, 0.0),
        "wide": (0.42, 0.0),
    }
    keys = {k.frame: k.shape for k in speech.keys}
    shape = None
    index = 0
    phone = None
    for number in range(speech.start_frame, speech.end_frame + 1):
        pose = frames[number - 1]["poses"].get(speech.actor)
        if pose is None:
            raise ValueError(
                f"Missing speaking pose for {speech.actor} at frame {number}"
            )
        shape = keys.get(number, shape)
        # Use the most recent event at the centre of the current output frame.
        centre = (2 * (number - cue_start) + 1) * 500
        while (
            index < len(speech.phonemes) and speech.phonemes[index].ms * FPS <= centre
        ):
            phone = speech.phonemes[index].phone
            index += 1
        level = levels[number - 1]
        if speech.smooth_levels:
            # Centered triangular kernel. Never read beyond this speaker's window.
            before = levels[number - 2] if number > speech.start_frame else 0.0
            after = levels[number] if number < speech.end_frame else 0.0
            level = (before + 2 * level + after) / 4
        opening, rounding = articulation(phone, level) if phone else (level, 0.0)
        if shape:
            opening, rounding = shapes[shape]
        pose.update(mouth_open=opening, mouth_round=rounding)
        if shape == "wide":
            pose["smile"] = 1.0


def prepare(
    root: Path, name: str, plan: Timeline, work: Path, *, archive=None
) -> tuple[dict, list[dict], Path | None]:
    """Freeze all timeline channels and audio before starting a renderer."""
    from ..backends import audio

    result, packets = assemble(ProjectManager(root), name, plan, archive=archive)
    frames = [f for p in packets for f in p["frames"]]
    cues = [c.model_dump(exclude={"speech"}) for c in plan.audio]
    stems = {i: work / str(i) for i, c in enumerate(plan.audio) if c.speech}
    for path in stems.values():
        path.mkdir()
    wav = (
        audio.mix(
            root,
            cues,
            plan.frames,
            work,
            stems=stems,
            capture=archive.audio if archive else None,
        )
        if cues
        else None
    )
    result["audio_tracks"] = len(cues)
    result["dialogue"] = []
    for index, cue in enumerate(plan.audio):
        if speech := cue.speech:
            voice = stems[index] / "audio.wav"
            lips(frames, speech, envelope(voice), cue.start_frame)
            result["dialogue"].append(speech.model_dump(exclude={"keys"}))
    return result, packets, wav


def run(root: Path, name: str, plan: Timeline, inspect: bool) -> dict:
    from ..backends.blender import render

    with TemporaryDirectory(prefix="kae-timeline-") as folder:
        result, packets, wav = prepare(root, name, plan, Path(folder))
        frames = [f for p in packets for f in p["frames"]]
        if inspect:
            result["samples"] = [
                dict(
                    frame=f["number"],
                    transforms=f["transforms"],
                    interactions=f.get("interactions", []),
                    mouths={
                        actor: [p["mouth_open"], p["mouth_round"]]
                        for actor, p in f["poses"].items()
                    },
                )
                for f in frames
            ]
            return result
        return result | render(
            root,
            {
                "profile": "studio",
                "fps": FPS,
                "settings": {"resolution": [1920, 1080]},
                "shots": packets,
            },
            wav=wav,
        )

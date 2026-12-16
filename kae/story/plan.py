"""Compile declarative blocking into an editable, self-contained KAE Story."""

from math import ceil, dist
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Annotated, Literal
import json
import wave

from pydantic import Field

from ..core.project import Conflict
from ..core.validation import Name, Text, Version
from ..core.workspace import _publish_config
from ..production import directory
from ..scene.geometry import Data, Vector, primitive
from . import Kit, Story
from .motion_math import route
from .voice import record, take
from .score import Score, mix
from .director import MOODS, camera_track, performance
from .coverage import coverage_track


class Place(Data):
    asset: Name
    position: Vector = Field(default_factory=lambda: [0.0, 0.0, 0.0])
    size: float = Field(default=1, gt=0, le=1000)
    obstacle: bool = False


class Row(Place):
    prefix: Name
    count: int = Field(ge=1, le=64)
    step: Vector


class Beat(Data):
    frames: int | None = Field(default=None, ge=4, le=480)


class Walk(Beat):
    gait: Literal["walk", "run"] = "walk"
    type: Literal["walk_to"]
    target: Name
    stop: float = Field(default=0.77, ge=0, le=100)
    speed: float = Field(default=1.15, gt=0.01, le=20)


class Pick(Beat):
    type: Literal["pick_up"]
    target: Name


class Look(Beat):
    type: Literal["look_at"]
    target: Name


class Give(Beat):
    type: Literal["give"]
    object: Name
    to: Name


class Drop(Beat):
    type: Literal["drop"]
    object: Name
    floor: float = Field(default=0, ge=-1000, le=1000)
    restitution: float = Field(default=0.38, ge=0, le=1)


class Say(Data):
    wav: Text | None = Field(default=None, exclude_if=lambda v: v is None)
    mood: Literal["neutral", "joy", "gentle", "concern", "curious"] = "neutral"
    pause: int = Field(default=0, ge=0, le=72)
    pitch: int | None = Field(default=None, ge=0, le=100)
    type: Literal["say"]
    text: Text = Field(max_length=500)
    speaker: Name | None = None
    listener: Name | None = Field(default=None, exclude_if=lambda v: v is None)
    language: Literal["en", "en-us", "vi", "vi-vn-x-south", "vi-vn-x-central"] = "en"
    speed: int = Field(default=150, ge=80, le=350)


type Step = Annotated[
    Walk | Pick | Look | Give | Drop | Say, Field(discriminator="type")
]


class VoiceProfile(Data):
    variant: Literal[
        "f1", "f2", "f3", "f4", "f5", "m1", "m2", "m3", "m4", "m5", "m6", "m7"
    ]
    pitch_shift: int = Field(default=0, ge=-30, le=30)
    pace: float = Field(default=1, ge=0.75, le=1.25)
    pause: int = Field(default=0, ge=0, le=24)


class Plan(Data):
    cinema: bool = Field(default=False, exclude_if=lambda v: not v)
    voices: dict[Name, VoiceProfile] = Field(
        default_factory=dict, max_length=96, exclude_if=lambda v: not v
    )
    studio: bool = False
    score: Score | None = None
    schema_version: Version
    id: Name = Field(max_length=64)
    actor: Name
    objects: dict[Name, Place] = Field(min_length=1, max_length=96)
    environment: list[Row] = Field(default_factory=list, max_length=12)
    actions: list[Step] = Field(min_length=1, max_length=32)
    radius: float = Field(default=0.37, gt=0, le=10)
    camera: Literal["follow", "wide", "director", "coverage"] = "follow"


def layout(plan: Plan, kit: Kit) -> dict[str, Place]:
    if plan.cinema and not plan.studio:
        raise ValueError("Cinema requires studio mode")
    objects = dict(plan.objects)
    for row in plan.environment:
        for i in range(row.count):
            key = f"{row.prefix}{i + 1}"
            if key in objects:
                raise ValueError(f"Duplicate placement {key}")
            objects[key] = Place(
                asset=row.asset,
                size=row.size,
                obstacle=row.obstacle,
                position=[x + i * d for x, d in zip(row.position, row.step)],
            )
    if plan.actor not in objects or any(
        o.asset not in kit.assets for o in objects.values()
    ):
        raise ValueError("Missing lead actor or kit asset")
    if (
        sum(len(kit.assets[o.asset].parts) for o in objects.values()) > 4096
        or sum(o.obstacle for o in objects.values()) > 32
    ):
        raise ValueError("Scene exceeds 4096 parts or 32 obstacles")
    return objects


def bounds(kit: Kit, obj: Place) -> tuple[list[float], list[float]]:
    asset = kit.assets[obj.asset]
    points = [
        part.transform.apply(v)
        for part in asset.parts
        for v in primitive(part.primitive)[0]
    ]
    return tuple(
        [x + obj.size * fn(axis) for x, axis in zip(obj.position, zip(*points))]
        for fn in (min, max)
    )


def interpolate(a: list, b: list, u: float) -> list[float]:
    return [x + (y - x) * u for x, y in zip(a, b)]


def travel(path: list, frames: int, ease: bool = False) -> list[list[float]]:
    lengths = [dist(a, b) for a, b in zip(path, path[1:])]
    if not lengths or not sum(lengths):
        return [list(path[0])] * frames
    if frames < len(lengths):
        raise ValueError("Not enough frames to round each corner")
    # Always visit the actual corners, even if timing is not an integer multiple.
    left = frames - len(lengths)
    counts = [1 + int(left * x / sum(lengths)) for x in lengths]
    for i in range(frames - sum(counts)):
        counts[i] += 1
    return [
        interpolate(a, b, (i / n) ** 2 * (3 - 2 * i / n) if ease else i / n)
        for a, b, n in zip(path, path[1:], counts)
        for i in range(1, n + 1)
    ]


def direct(
    plan: Plan, kit: Kit, work: Path, *, root: Path | None = None
) -> tuple[Story, list[dict]]:
    places = layout(plan, kit)
    objects = {
        k: o.model_dump(exclude={"obstacle"}) | dict(plays=[])
        for k, o in places.items()
    }
    lead = plan.actor
    actor = places[lead]

    def parts(name: str) -> dict:
        if name not in places:
            raise ValueError(f"Unknown placement {name}")
        return {p.id: p for p in kit.assets[places[name].asset].parts}

    def group(name: str, tag: str) -> str:
        result = next((p.id for p in parts(name).values() if tag in p.groups), None)
        if not result:
            raise ValueError(f"{name} requires group {tag}")
        return result

    def prop(name: str) -> Place:
        if name == lead or name not in places:
            raise ValueError(f"Invalid target {name}")
        return places[name]

    boxes = []
    for k, obj in places.items():
        if obj.obstacle and k != lead:
            a, b = bounds(kit, obj)
            boxes.append((a[0], a[1], b[0], b[1]))
    if plan.voices.keys() - places.keys():
        raise ValueError("Unknown actor in voices")
    moves = dict(kit.actions)
    grips = []
    lines = []
    events = []
    camera = {}
    frames = 1
    xy = [actor.position[:2]]
    walks = []
    held = {}
    audio = []
    seen = set()
    focus = actor.position[:2]

    def action(who: str, tag: str | None, start: int, end: int, keys: list) -> None:
        name = f"auto-{len(moves)}"
        while name in moves:
            name += "x"
        moves[name] = dict(group=tag, keys=keys)
        objects[who]["plays"].append(dict(action=name, start=start, end=end))

    def hand(who: str, side: str, start: int, end: int, close: bool) -> str:
        arm = group(who, "arm" + side)
        d = 1 if side == "R" else -1
        sign = 1 if close else -1
        # Plays hold the last key. Opening adds the inverse of the grip pose.
        carry = [sign * 0.085 * d, sign * -0.15, sign * 0.055]
        action(who, "arm" + side, start, end, [dict(at=0), dict(at=1, position=carry)])
        if any("finger" + side in p.groups for p in parts(who).values()):
            action(
                who,
                "finger" + side,
                start,
                end,
                [dict(at=0), dict(at=1, rotation_deg=[sign * 38, 0, 0])],
            )
        return arm

    def receive(who: str, name: str, side: str, start: int, duration: int) -> None:
        d = 1 if side == "R" else -1
        arm = hand(who, side, start, start + duration, True)
        g = dict(
            actor=who,
            prop=name,
            part=arm,
            start=start,
            end=480,
            approach=duration,
            offset=[0.13 * d, -0.14, 0.09],
        )
        grips.append(g)
        held[name] = g

    def aim(pos: list, wide: float = 0.0) -> dict:
        size = actor.size
        return dict(
            position=[
                pos[0],
                pos[1] - max(7.65 * size, wide),
                1.72 * size + actor.position[2],
            ],
            target=[pos[0], pos[1], 1.15 * size + actor.position[2]],
            lens_mm=47,
        )

    camera[1] = aim(focus)
    for index, step in enumerate(plan.actions):
        start = frames if not index else frames + 1
        target = focus
        duration = step.frames or 30 if isinstance(step, Beat) else 0
        path = None
        if isinstance(step, Walk):
            dest = prop(step.target).position
            origin = xy[-1]
            length = dist(origin, dest[:2])
            stop = (
                interpolate(origin, dest[:2], max(0.0, 1 - step.stop / length))
                if length
                else origin
            )
            path = route(tuple(origin), tuple(stop), boxes, plan.radius)
            distance = sum(dist(a, b) for a, b in zip(path, path[1:]))
            duration = step.frames or max(
                8,
                ceil(distance * 24 / (step.speed * (1.44 if step.gait == "run" else 1)))
                + 1,
            )
            if start + duration - 1 > 480:
                raise ValueError("Plan exceeds 480 frames")
            if start > 1:
                xy.append(origin)
            xy.extend(travel(path, duration - 1, plan.studio))
            walks.append((start, len(xy), step.gait))
            target = xy[-1]
        elif isinstance(step, Say):
            who = step.speaker or lead
            parts(who)
            if not kit.assets[places[who].asset].mouth:
                raise ValueError("Speech requires a mouth")
            if step.listener is not None and (
                not plan.studio
                or step.listener == who
                or step.listener not in places
                or not any("eye" in p.groups for p in parts(step.listener).values())
            ):
                raise ValueError(
                    "A listener requires studio and a different actor with eyes"
                )
            pitch, spread, ratio, _, smile = MOODS[step.mood]
            profile = plan.voices.get(who)
            voice = step.language
            if profile:
                voice += "+" + profile.variant
                ratio *= profile.pace
                pitch = max(0, min(100, pitch + profile.pitch_shift))
            if step.wav is not None:
                rate, pcm, phones = take(root or work, step.wav)
            else:
                rate, pcm, phones = record(
                    work / f"voice{index}.wav",
                    voice,
                    step.text,
                    max(80, min(350, round(step.speed * ratio))),
                    step.pitch if step.pitch is not None else pitch,
                    spread,
                )
            duration = max(4, ceil(len(pcm) * 12 / rate) + 2)
            audio.append((start, rate, pcm))
            lines.append(
                dict(
                    speaker=who,
                    actor=who,
                    start=start,
                    end=start + duration - 1,
                    text=step.text,
                    phonemes=phones,
                )
            )
            target = xy[-1] if who == lead else places[who].position[:2]
            if duration >= 14 and any("eye" in p.groups for p in parts(who).values()):
                blink = (
                    start
                    + min(duration - 7, duration * (2 + (len(lines) - 1) % 3) // 8)
                    if plan.studio
                    else start + 3
                )
                objects[who]["plays"].append(
                    dict(action="kae-blink", start=blink, end=blink + 6)
                )
                objects[who].setdefault("expressions", []).append(
                    dict(
                        start=start,
                        end=start + duration - 1,
                        ease=min(9, duration // 3),
                        smile=smile if step.mood != "neutral" else 0.55,
                        open_jaw=0.1,
                    )
                )
            duration += step.pause + (profile.pause if profile else 0)
            if who != lead:
                target = interpolate(xy[-1], target, 0.73)
        elif isinstance(step, Look):
            other = prop(step.target)
            target = interpolate(xy[-1], other.position[:2], 0.5)
            objects[lead].setdefault("controls", {}).setdefault("looks", []).append(
                dict(
                    start=start,
                    end=start + duration - 1,
                    target=step.target,
                    ease=min(6, (duration - 1) // 2),
                )
            )
        elif isinstance(step, Pick):
            o = prop(step.target)
            if any(g["actor"] == lead for g in held.values()) or step.target in seen:
                raise ValueError("Pick requires a free hand and unused prop")
            if dist(xy[-1], o.position[:2]) > 1.35 * actor.size:
                raise ValueError("Prop out of reach; walk closer")
            side = "R" if o.position[0] >= xy[-1][0] else "L"
            receive(lead, step.target, side, start, duration // 2)
            seen.add(step.target)
            target = interpolate(xy[-1], o.position[:2], 0.55)
            if any("eye" in p.groups for p in parts(lead).values()):
                objects[lead].setdefault("controls", {}).setdefault("looks", []).append(
                    dict(
                        start=start,
                        end=start + duration - 1,
                        target=step.target,
                        ease=min(8, (duration - 1) // 2),
                        yaw=16,
                        pitch=20,
                    )
                )
        else:
            if step.object not in held or held[step.object]["actor"] != lead:
                raise ValueError("Actor must hold this object first")
            g = held.pop(step.object)
            g["end"] = start - 1
            side = "R" if "armR" in parts(lead)[g["part"]].groups else "L"
            hand(lead, side, start, start + duration - 1, False)
            if isinstance(step, Give):
                other = prop(step.to)
                if any(h["actor"] == step.to for h in held.values()):
                    raise ValueError("Recipient already holds a prop")
                if dist(xy[-1], other.position[:2]) > 1.14 * (actor.size + other.size):
                    raise ValueError("Recipient out of reach")
                receive(
                    step.to,
                    step.object,
                    "L" if other.position[0] > xy[-1][0] else "R",
                    start,
                    duration // 2,
                )
                target = interpolate(xy[-1], other.position[:2], 0.5)
            else:
                item = places[step.object]
                g.update(
                    drop_floor=step.floor + item.position[2] - bounds(kit, item)[0][2],
                    bounce=step.restitution,
                )
        frames = start + duration - 1
        if frames > 480:
            raise ValueError("Plan exceeds 480 frames")
        xy.extend([xy[-1]] * (frames - len(xy)))
        events.append(dict(type=step.type, start=start, end=frames, path=path))
        if path:
            for f in range(start, frames + 1):
                camera[f] = aim(xy[f - 1])
        else:
            camera[start] = camera[max(camera)]
            end_view = aim(target)
            end_view["lens_mm"] = 51 if isinstance(step, (Say, Pick)) else 47
            end_view["target"][2] += (0.15 if isinstance(step, Say) else 0) * actor.size
            camera[frames] = end_view
        focus = target
    for g in held.values():
        g["end"] = frames
    if walks:
        walk_tracks(actor, parts(lead), xy, walks, objects[lead], action, lead)
    if plan.studio:
        performance(plan, places, kit, objects, events, xy, grips, lines)
    if plan.camera == "director":
        camera = camera_track(plan, places, kit, xy, events)
    if plan.camera == "coverage":
        camera = coverage_track(plan, places, kit, xy, events, lines, bounds)
    if plan.camera == "wide":
        lo, hi = zip(*(bounds(kit, obj) for obj in places.values()))
        center = [(min(a) + max(b)) / 2 for a, b in zip(zip(*lo), zip(*hi))]
        spread = max(max(b) - min(a) for a, b in zip(zip(*lo), zip(*hi)))
        camera = {
            1: dict(
                position=[center[0], center[1] - max(4.0, spread * 3), center[2] + 0.5],
                target=center,
                lens_mm=45,
            )
        }
    movie = dict(
        camera=camera[1],
        camera_keys=[
            {"frame": f, "transition": "smooth", **camera[f]}
            for f in sorted(camera)
            if f > 1
        ],
        background=[0.79, 0.9, 0.96],
    )
    soundtrack = None
    if audio or plan.score:
        rate = audio[0][1] if audio else 22050
        buf = bytearray((frames * rate // 24) * 2)
        for first, hz, pcm in audio:
            if hz != rate:
                raise ValueError("Inconsistent speech sample rate")
            offset = ((first - 1) * rate // 24) * 2
            buf[offset : offset + len(pcm)] = pcm
        with wave.open(str(work / "mix.wav"), "wb") as w:
            w.setparams((1, 2, rate, 0, "NONE", ""))
            if plan.score:
                limbs = objects[lead].get("controls", {}).get("limbs", [])
                steps = sorted(
                    {
                        b["frame"]
                        for limb in limbs
                        for a, b in zip(limb["goals"], limb["goals"][1:])
                        if a["position"][2] > b["position"][2]
                    }
                )
                if not limbs:
                    steps = [
                        f
                        for a, b, gait in walks
                        for f in range(a + 4, b + 1, 6 if gait == "run" else 10)
                    ]
                w.writeframes(mix(buf, rate, plan.score, lines, steps, events))
            else:
                w.writeframes(buf)
        soundtrack = f"outputs/plans/{plan.id}/mix.wav"
    shot = dict(
        studio=plan.studio,
        cinema=plan.cinema,
        id="main",
        frames=frames,
        objects=objects,
        movie=movie,
        grips=grips,
        dialogue=lines,
    )
    story = Story.model_validate(
        dict(
            schema_version=1,
            id=plan.id,
            materials=kit.materials,
            assets=kit.assets,
            actions=moves,
            shots=[shot],
            soundtrack=soundtrack,
        )
    )
    return story, events


def walk_tracks(
    actor: Place, parts: dict, xy: list, walks: list, placement: dict, action, lead: str
) -> None:
    last = len(xy)
    chains = all(
        k in parts
        for k in ["hip", "shoeL", "shoeR", "thighL", "thighR", "shinL", "shinR"]
    )
    keys = []
    for i, (x, y) in enumerate(xy):
        keys.append(
            dict(
                at=i / (last - 1),
                position=[
                    (x - actor.position[0]) / actor.size,
                    (y - actor.position[1]) / actor.size,
                    -0.08 if chains else 0.0,
                ],
            )
        )
    action(lead, None, 1, last, keys)
    groups = {g for p in parts.values() for g in p.groups}
    if not {"legL", "legR"} <= groups:
        raise ValueError("Walking requires legL and legR")
    for start, end, gait in walks:
        play = dict(
            action="kae-" + gait,
            start=start,
            end=end,
            repeat=max(1, round((end - start) / (14 if gait == "run" else 20))),
        )
        if chains:
            arms = sorted(groups & {"armL", "armR", "tail"})
            if not arms:
                continue
            play["mix"] = dict(
                layer="swing", mask=arms, fade_in=1, fade_out=1, weight=0.65
            )
        placement["plays"].append(play)
    if not chains:
        return
    limbs = []
    for side, index in [("L", 0), ("R", 1)]:
        shoe = parts["shoe" + side]
        local = shoe.transform.position

        def goal(f: int, lift: float = 0.0) -> list:
            return [
                xy[f - 1][0] + local[0] * actor.size,
                xy[f - 1][1] + local[1] * actor.size,
                actor.position[2] + lift * actor.size,
            ]

        goals = {1: goal(1)}
        for start, end, gait in walks:
            # Alternate swing and stance. Each stride finishes with both feet down.
            n = max(2, 2 * round((end - start) / (12 if gait == "run" else 18)))
            for j in range(index, n, 2):
                a = start + round(j * (end - start) / n)
                b = start + round((j + 1) * (end - start) / n)
                dest = goal(
                    min(end, b + round((end - start) / n / 2)) if j < n - 2 else end
                )
                prev = goals[max(goals)]
                goals[a] = prev
                mid = interpolate(prev, dest, 0.5)
                mid[2] += (0.18 if gait == "run" else 0.12) * actor.size
                if b - a > 1:
                    goals[(a + b) // 2] = mid
                goals[b] = dest
        hip = parts["hip"].transform.position
        limbs.append(
            dict(
                anchor="hip",
                upper="thigh" + side,
                lower="shin" + side,
                foot="shoe" + side,
                offset=[local[0] - hip[0], local[1] - hip[1], 0.0],
                pole=[
                    xy[0][0],
                    min(y for _, y in xy) - 8,
                    actor.position[2] + 0.45 * actor.size,
                ],
                goals=[dict(frame=f, position=g) for f, g in sorted(goals.items())],
            )
        )
    placement.setdefault("controls", {})["limbs"] = limbs


def publish(root: Path, plan: Plan, kit: Kit) -> dict:
    folder = directory(directory(root / "outputs") / "plans")
    dest = folder / plan.id
    if dest.exists(follow_symlinks=False):
        raise Conflict("Plan already exists")
    with TemporaryDirectory(dir=folder) as temp:
        work = Path(temp) / "plan"
        work.mkdir()
        story, events = direct(plan, kit, work, root=root)
        from .compile import compile_take

        compile_take(story, story.shots[0], 1, story.shots[0].frames)
        (work / "story.json").write_text(
            story.model_dump_json(exclude_none=True, indent=2) + "\n"
        )
        (work / "events.json").write_text(json.dumps(events, indent=2) + "\n")
        try:
            _publish_config(work, dest)
        except FileExistsError as exc:
            raise Conflict("Plan already exists") from exc
    return dict(
        path=str((dest / "story.json").relative_to(root)),
        shot="main",
        frames=story.shots[0].frames,
        soundtrack=story.soundtrack,
        events=events,
    )

"""Bake reusable group curves and phoneme events into ordinary v2 animation."""

from bisect import bisect_right
from functools import lru_cache
from math import ceil, floor, sin, tau
from ..animation import Animation, Track, Keyframe
from ..scene import Scene, Solid
from ..scene.geometry import Transform
from ..render.timeline import articulation
from ..character.presets import Performance
from .controls import bake, dependencies
from .layers import mix_layers
from .face import TAGS
from .props import attach
from .posture import adjust
from . import Action, Story, Take, Play, Line


def _phase(play: Play, f: int) -> float:
    t = min(1.0, max(0.0, (f - play.start) / (play.end - play.start))) * play.repeat
    return t % 1 if t < play.repeat else 1.0


def offset(action: Action, play: Play, f: int) -> Transform:
    phase = _phase(play, f)
    keys = action.keys
    i = min(len(keys) - 1, bisect_right(keys, phase, key=lambda k: k.at))
    a, b = keys[i - 1 : i + 1]
    u = (phase - a.at) / (b.at - a.at)

    def blend(x: list[float], y: list[float]) -> list[float]:
        if u == 1.0:
            return y.copy()
        return [v + (w - v) * u for v, w in zip(x, y)]

    return Transform(
        position=blend(a.position, b.position),
        scale=blend(a.scale, b.scale),
        rotation_deg=blend(a.rotation_deg, b.rotation_deg),
    )


def mouth(lines: list[Line], f: int, precise: bool = False) -> tuple[float, float]:
    for line in lines:
        if line.start <= f <= line.end:
            j = bisect_right(
                line.phonemes,
                (f - line.start + 0.5) * 1000 / 24,
                key=lambda mark: mark.ms,
            )
            if precise:
                # Do not miss short bilabials between consecutive frame centres.
                left = (f - line.start) * 1000 / 24
                k = bisect_right(line.phonemes, left, key=lambda mark: mark.ms)
                for idx in range(k, len(line.phonemes)):
                    phone = line.phonemes[idx]
                    if phone.ms >= left + 1000 / 24:
                        break
                    if phone.phone.lstrip("'%,") in ("p", "b", "m", "m:"):
                        return 0.0, 0.0
            if j:
                return articulation(line.phonemes[j - 1].phone, 1.0)
    return 0.0, 0.0


def secondary(
    t: Transform, groups: set[str], part: str, size: float, phase: int, frame: int
) -> None:
    """Always sample in shot time, including windows starting after frame 1."""
    a = tau * (frame - 1) / 24
    wind = sin(0.33 * a + phase) + 0.28 * sin(0.73 * a + phase)
    if "breeze" in groups:
        t.position[0] += 0.028 * size * wind
        t.rotation_deg[1] += 4 * wind
    if "rain" in groups:
        fall = ((frame - 1) * 0.13 + phase * 0.29 + t.position[2]) % 3.6
        t.position[2] = 3.6 - fall
        t.position[0] -= 0.14 * fall
    if "hover" in groups:
        t.position[0] += 0.46 * sin(0.27 * a)
        t.position[2] += 0.12 * sin(0.75 * a)
    if "cloud" in groups:
        t.position[0] += size * 0.055 * (frame - 1) / 24
    if "ripple" in groups:
        t.scale[0] *= 1 + 0.22 * sin(a * 0.53 + phase)
        t.position[0] += 0.08 * wind * size
    if "flutter" in groups:
        t.rotation_deg[1] += 7 * wind
    if "torso" in groups:
        t.position[2] += 0.012 * size * sin(a * 0.29 + phase)
        if part.startswith(("ear", "inner")):
            t.rotation_deg[1] += (1 if part.endswith("L") else -1) * (
                2.3 * wind + 5 * max(0, sin(a * 0.56 + phase)) ** 14
            )


def _key_frames(action: Action, play: Play, start: int, last: int) -> set[int]:
    """Compute boundaries once per play, only for intersecting repetitions."""
    result = {start, last}
    span = play.end - play.start
    first = max(0, (start - play.start) * play.repeat // span - 1)
    stop = min(play.repeat, (last - play.start) * play.repeat // span + 2)
    for i in range(first, stop):
        for k in action.keys:
            f = play.start + (i + k.at) * span / play.repeat
            if start - 1 < f < last + 1:
                result.update((floor(f), ceil(f)))
    return {f for f in result if start <= f <= last}


def compile_take(
    story: Story, shot: Take, start: int, count: int
) -> tuple[Scene, Animation, dict]:
    last = start + count - 1
    solids = []
    tracks = []
    dense = dependencies(shot, story.assets)
    contacts = {}
    for name, obj in shot.objects.items():
        asset = story.assets[obj.asset]
        lines = [line for line in shot.dialogue if line.actor == name]
        builtins = [p for p in obj.plays if p.action not in story.actions]
        performance = Performance(asset) if builtins else None
        spans = {
            id(p): _key_frames(story.actions[p.action], p, start, last)
            for p in obj.plays
            if p.action in story.actions
        }
        for part in asset.parts:

            def allowed(p: Play) -> bool:
                return (
                    not p.mix
                    or not p.mix.mask
                    or bool(set(p.mix.mask).intersection(part.groups))
                )

            plays = [
                (story.actions[p.action], p)
                for p in obj.plays
                if allowed(p)
                and p.action in story.actions
                and story.actions[p.action].group in [None, *part.groups]
            ]
            speaking = lines if asset.mouth == part.id else []
            active = [
                p
                for p in builtins
                if allowed(p) and performance and performance.affects(p.action, part)
            ]
            anchors = (
                {
                    cue.start
                    for cue in obj.controls.plants
                    if cue.group in part.groups
                    and cue.start <= last
                    and cue.end >= start
                }
                if obj.controls
                else set()
            )
            moving = shot.cinema and bool(
                {"breeze", "cloud", "ripple", "flutter", "torso", "rain", "hover"}
                & set(part.groups)
            )
            frames = (
                set(range(start, last + 1))
                if moving
                or obj.gestures
                or obj.ground_anchor
                or (name, part.id) in dense
                or any(p.mix for p in active)
                or any(p.mix for _, p in plays)
                else {start, last}
            )
            features = set(part.groups)
            if asset.mouth == part.id:
                features.add("mouth")
            expressions = obj.expressions if features & TAGS else []
            for cue in expressions:
                frames.update(
                    range(max(start, cue.start - 1), min(last, cue.end + 1) + 1)
                )
            for p in active:
                frames.update(range(max(start, p.start), min(last, p.end) + 1))
            for _, p in plays:
                frames.update(spans[id(p)])
            for line in speaking:
                frames.update(
                    range(max(start, line.start - 1), min(last, line.end + 1) + 1)
                )
            keys = []
            for f in sorted({x for x in frames if start <= x <= last} | anchors):
                t = part.transform.snapshot()
                samples = [(play, offset(act, play, f)) for act, play in plays]
                if performance:
                    samples.extend(
                        (p, performance.sample(p.action, part, _phase(p, f)))
                        for p in active
                        if p.start < f < p.end
                    )
                for d in mix_layers(samples, f):
                    for i in range(3):
                        t.position[i] += d.position[i]
                        t.rotation_deg[i] += d.rotation_deg[i]
                        t.scale[i] *= d.scale[i]
                for i in range(3):
                    t.position[i] = obj.position[i] + t.position[i] * obj.size
                    t.scale[i] *= obj.size
                for cue in expressions:
                    cue.apply(t, features, f, part.transform.position[0] * obj.size)
                if moving:
                    secondary(
                        t, features, part.id, obj.size, sum(map(ord, name)) % 29, f
                    )
                op, rounding = mouth(speaking, f, shot.cinema)
                if shot.studio and speaking and op:
                    # Coarticulation around an open vowel. Preserve closed lips.
                    pre = mouth(speaking, f - 1)
                    post = mouth(speaking, f + 1)
                    op = 0.7 * op + 0.15 * (pre[0] + post[0])
                    rounding = 0.7 * rounding + 0.15 * (pre[1] + post[1])
                t.scale[0] *= 1 - 0.42 * rounding
                t.scale[2] *= 1 + (1.65 if shot.cinema else 2.8) * op
                if f in anchors:
                    contacts[name, part.id, f] = tuple(t.position)
                if f < start:
                    continue
                keys.append(
                    Keyframe(
                        frame=f - start + 1,
                        transform=t.snapshot(),
                    )
                )
            oid = f"{name}.{part.id}"
            solids.append(
                Solid(
                    id=oid,
                    kind="solid",
                    primitive=part.primitive,
                    material_id=part.material_id,
                    transform=keys[0].transform,
                )
            )
            if any(k.transform != keys[0].transform for k in keys[1:]):
                tracks.append(Track(object_id=oid, keyframes=keys))
    adjust(shot, story.assets, solids, tracks, start, count)
    bake(shot, story.assets, solids, tracks, contacts, start, count)
    if shot.grips:

        @lru_cache(maxsize=4)
        def snapshot(f: int) -> dict[str, Transform]:
            raw = shot.model_copy(update={"grips": []})
            before, _, _ = compile_take(story, raw, f, 1)
            return {s.id: s.transform for s in before.objects}

        attach(shot, story.assets, solids, tracks, start, count, snapshot)
    scene = Scene(
        schema_version=2,
        id=shot.id,
        name=shot.id,
        objects=solids,
        materials=story.materials,
    )
    clip = Animation(
        schema_version=2,
        id=shot.id,
        name=shot.id,
        scene_id=shot.id,
        duration_frames=count,
        tracks=tracks,
    )
    movie = shot.movie.model_dump(exclude_none=True)
    if shot.movie.camera_keys:

        def cam(f: int) -> dict:
            return shot.movie.camera_at(f, shot.frames)["camera"]

        movie.update(
            camera=cam(start),
            camera_keys=[
                dict(frame=f - start + 1, transition="linear", **cam(f))
                for f in range(start + 1, last + 1)
            ],
        )
    return scene, clip, movie

"""Verify preview provenance, decoded images and contact invariants."""

from hashlib import sha256
from functools import lru_cache
from itertools import combinations, product
from math import dist, hypot
from pathlib import Path
import json

from ..animation import Animation
from ..backends.audio import _read_source
from ..scene.geometry import Point, Transform, primitive
from . import Story, Take
from .compile import compile_take
from .preview import _receipt
from .quality import inspect_video


_CORNERS = tuple(product((-0.5, 0.5), repeat=3))


def _unit(v: Point) -> Point:
    length = hypot(*v)
    return tuple(x / length for x in v)


def _cross(a: Point, b: Point) -> Point:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _dot(a: Point, b: Point) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))


def _frustum(camera: dict) -> tuple[Point, tuple[Point, ...]]:
    eye = tuple(camera["position"])
    forward = _unit(tuple(b - a for a, b in zip(eye, camera["target"], strict=True)))
    reference = (0.0, 0.0, 1.0) if abs(forward[2]) < 0.99999 else (0.0, 1.0, 0.0)
    right = _unit(_cross(forward, reference))
    up = _cross(right, forward)
    width = 18 / camera["lens_mm"]
    height = width * 9 / 16
    sides = tuple(
        tuple(v * extent + s * a for v, a in zip(forward, axis, strict=True))
        for axis, extent in ((right, width), (up, height))
        for s in (-1, 1)
    )
    return eye, (*sides, forward, tuple(-x for x in forward))


@lru_cache(maxsize=3)
def _mesh(kind: str) -> tuple[Point, ...]:
    return tuple(primitive(kind)[0])


def _studio_issues(
    story: Story, shot: Take, rest: dict[str, Transform], clip: Animation
) -> list[dict]:
    characters = {}
    for name, placement in shot.objects.items():
        parts = story.assets[placement.asset].parts
        if any("eye" in part.groups for part in parts):
            characters[name] = parts
    body_references = []
    if shot.physics:
        for body in shot.physics.bodies:
            placement = shot.objects[body.actor]
            part = story.assets[placement.asset].parts[0]
            body_references.append((body, f"{body.actor}.{part.id}"))

    findings = {}
    for frame in range(1, shot.frames + 1):
        pose = clip.sample(frame)
        camera = shot.movie.camera_at(frame, shot.frames).get("camera")
        eye, planes = _frustum(camera or shot.movie.camera.model_dump())

        def projected(point: Point, plane: Point, origin: float = 0.0) -> float:
            return (
                _dot(tuple(x - y for x, y in zip(point, eye, strict=True)), plane)
                + origin
            )

        def record(code: str, actors: tuple[str, ...], value: float = 0.0) -> None:
            # Combine successive frames for the same defect into one issue.
            entries = findings.setdefault((code, actors), [])
            if not entries or entries[-1]["end_frame"] + 1 != frame:
                entries.append(
                    dict(
                        code=code,
                        actors=list(actors),
                        start_frame=frame,
                        end_frame=frame,
                    )
                )
            issue = entries[-1]
            issue["end_frame"] = frame
            if value:
                issue["metres"] = max(issue.get("metres", 0.0), value)

        for actor, parts in characters.items():
            corners = []
            head = []
            eyes = []
            for part in parts:
                key = f"{actor}.{part.id}"
                t = pose.get(key, rest[key])
                corners.extend(t.apply(point) for point in _CORNERS)
                if "head" in part.groups or "eye" in part.groups:
                    # Test the conservative box first. Only expand exact head
                    # vertices if that box touches the top of the image.
                    if any(projected(p, planes[2]) < -0.005 for p in corners[-8:]):
                        head.extend(t.apply(point) for point in _mesh(part.primitive))
                if "eye" in part.groups:
                    eyes.append(tuple(t.position))
            offsets = (0.0, 0.0, 0.0, 0.0, -0.01, 10000.0)
            if any(
                max(projected(point, plane, margin) for point in corners) < 0.0
                for plane, margin in zip(planes, offsets, strict=True)
            ):
                record("actor_out_of_frame", (actor,))
            elif (
                any(
                    all(
                        projected(point, p, m) >= 0.0
                        for p, m in zip(planes, offsets, strict=True)
                    )
                    for point in eyes
                )
                and head
                and min(projected(point, planes[2]) for point in head) < -0.005
            ):
                record("head_cropped", (actor,))

        for (a, a_ref), (b, b_ref) in combinations(body_references, 2):
            a_pos, b_pos = pose.get(a_ref, rest[a_ref]), pose.get(b_ref, rest[b_ref])
            # The first solid's displacement equals the dynamic proxy's
            # displacement from the initial placement center.
            ca = [
                origin + x - y
                for origin, x, y in zip(
                    shot.objects[a.actor].position,
                    a_pos.position,
                    rest[a_ref].position,
                    strict=True,
                )
            ]
            cb = [
                origin + x - y
                for origin, x, y in zip(
                    shot.objects[b.actor].position,
                    b_pos.position,
                    rest[b_ref].position,
                    strict=True,
                )
            ]
            penetration = a.radius + b.radius - dist(ca, cb)
            if penetration > max(0.002, min(a.radius, b.radius) * 0.02):
                record(
                    "body_penetration", tuple(sorted((a.actor, b.actor))), penetration
                )
    return sorted(
        (issue for intervals in findings.values() for issue in intervals),
        key=lambda issue: (issue["start_frame"], issue["code"], issue["actors"]),
    )


def motion_issues(story: Story, shot: Take) -> list[dict]:
    scene, clip, _ = compile_take(story, shot, 1, shot.frames)
    rest = {s.id: s.transform for s in scene.objects}
    tracks = {t.object_id: t for t in clip.tracks}

    def at(key: str, f: int) -> list[float]:
        return tracks[key]._sample(f).position if key in tracks else rest[key].position

    issues = []
    for actor, obj in shot.objects.items():
        if not obj.controls:
            continue
        for limb in obj.controls.limbs:
            key = f"{actor}.{limb.foot}"
            errors = []
            for f in range(1, shot.frames + 1):
                # A clamped IK solution may miss the horizontal target.
                error = dist(at(key, f)[:2], limb.goal(f)[:2])
                if error > 0.01:
                    errors.append((f, error))
            if errors:
                worst = max(errors, key=lambda e: e[1])
                issues.append(
                    dict(
                        code="foot_target",
                        part=key,
                        frame=worst[0],
                        metres=worst[1],
                        count=len(errors),
                    )
                )
        for plant in obj.controls.plants:
            for p in story.assets[obj.asset].parts:
                if plant.group not in p.groups:
                    continue
                key = f"{actor}.{p.id}"
                first = plant.start + plant.ease
                anchor = at(key, first)
                for f in range(first + 1, plant.end - plant.ease + 1):
                    if dist(anchor[:2], at(key, f)[:2]) > 0.001:
                        issues.append(dict(code="slide", part=key, frame=f))
                        break
    if shot.studio:
        issues.extend(_studio_issues(story, shot, rest, clip))
    return issues


def review(root: Path, story: Story, clip: str, width: int) -> dict:
    shot = next((s for s in story.shots if s.id == clip), None)
    if (
        not shot
        or shot.frames > 480
        or width not in (640, 1280, 1920)
        or len(clip) > 128
    ):
        raise ValueError("Expected a full preview of one shot up to 480 frames")
    name = f"{story.id}-{shot.id}-1-{shot.frames}-{width}"
    folder = root / "outputs" / "previews" / name
    movie = folder / "movie.mp4"
    receipt = folder / "source.json"
    if (
        any(
            p.is_symlink()
            for p in (movie, receipt, folder, folder.parent, folder.parent.parent)
        )
        or not receipt.is_file()
        or not movie.is_file()
    ):
        raise ValueError("Render the full preview for this shot and width first")
    audio = (
        sha256(_read_source(root, story.soundtrack)).hexdigest()
        if story.soundtrack
        else None
    )
    if json.loads(receipt.read_text()) != _receipt(story, movie, audio, name):
        raise ValueError("Preview does not match story, audio or video")
    result = inspect_video(movie, shot.frames)
    issues = result["issues"]
    if (result["width"], result["height"]) != (width, width * 9 // 16):
        issues.append(dict(code="resolution"))
    issues.extend(motion_issues(story, shot))
    result["passed"] = not issues
    result["path"] = str(movie.relative_to(root))
    return result

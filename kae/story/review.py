"""Verify preview provenance, decoded images and contact invariants."""

from hashlib import sha256
from math import dist
from pathlib import Path
import json

from ..backends.audio import _read_source
from . import Story, Take
from .compile import compile_take
from .preview import _receipt
from .quality import inspect_video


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

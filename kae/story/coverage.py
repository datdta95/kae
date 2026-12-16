"""Compose predictable coverage from world-space cast and prop bounds."""

from collections.abc import Callable
from itertools import product
from math import cos, sin
from typing import TYPE_CHECKING

from .director import conversation

if TYPE_CHECKING:
    from . import Kit
    from .plan import Place, Plan


def coverage_track(
    plan: "Plan",
    places: dict[str, "Place"],
    kit: "Kit",
    xy: list,
    events: list[dict],
    lines: list[dict],
    bounds: Callable[["Kit", "Place"], tuple[list[float], list[float]]],
) -> dict:
    cast = [
        name
        for name, obj in places.items()
        if any("eye" in part.groups for part in kit.assets[obj.asset].parts)
    ]
    turns = conversation(plan, places, kit, xy, lines)
    boxes = {name: bounds(kit, obj) for name, obj in places.items()}
    keys = {}
    for step, event in zip(plan.actions, events, strict=True):
        first, last = event["start"], event["end"]
        names = [plan.actor, *cast]
        yaw, lens, margin = 0.06, 43, 1.25
        chest = False
        if step.type == "say":
            _, speaker, listener, _ = turns[first]
            names = [speaker] + ([listener] if listener else [])
            flank = (
                places[listener].position[0] - places[speaker].position[0]
                if listener
                else 0.0
            )
            if listener == plan.actor:
                flank = xy[first - 1][0] - places[speaker].position[0]
            elif listener and speaker == plan.actor:
                flank = places[listener].position[0] - xy[first - 1][0]
            yaw, lens, margin = (0.26 if flank > 0 else -0.26), 50, 1.28
            chest = True
        elif step.type in ("give", "drop"):
            names.extend([step.object])
            if step.type == "give":
                names.append(step.to)
            yaw, lens, margin = 0.05, 48, 1.18
        elif step.type in ("pick_up", "look_at"):
            names.append(step.target)
            yaw, lens, margin = 0.13, 46, 1.17

        frames = (
            range(first, last + 1) if step.type == "walk_to" else sorted({first, last})
        )
        right = (cos(yaw), sin(yaw))
        forward = (-sin(yaw), cos(yaw))
        for frame in frames:
            points = []
            for name in dict.fromkeys(names):
                lo, hi = [list(axis) for axis in boxes[name]]
                if name == plan.actor:
                    for axis in range(2):
                        delta = xy[frame - 1][axis] - places[name].position[axis]
                        lo[axis] += delta
                        hi[axis] += delta
                if chest:
                    lo[2] += (hi[2] - lo[2]) * 0.35
                points.extend(product(*(zip(lo, hi))))
            center = [
                (min(axis) + max(axis)) * 0.5 for axis in zip(*points, strict=True)
            ]
            half_fov = 18.0 / lens
            distance = 0.3
            for x, y, z in points:
                u, v = x - center[0], y - center[1]
                side = u * right[0] + v * right[1]
                depth = u * forward[0] + v * forward[1]
                span = max(abs(side), abs(z - center[2]) * 16 / 9)
                distance = max(distance, span * margin / half_fov - depth + 0.15)
            if chest:
                # Gentle push while retaining headroom above neutral rig bounds.
                distance *= 1.08 - 0.07 * (frame - first) / max(1, last - first)
            keys[frame] = dict(
                position=[
                    center[0] - forward[0] * distance,
                    center[1] - forward[1] * distance,
                    center[2],
                ],
                target=center,
                lens_mm=lens,
            )
            if frame == first and frame > 1:
                keys[frame]["transition"] = "cut"
    return keys

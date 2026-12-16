"""Beat-aware camera, face, reach and reaction cues for editable plans."""

from math import atan2, degrees, dist
from typing import Any

# eSpeak pitch and range, speaking-rate ratio, brow, smile
MOODS = {
    "neutral": (50, 50, 1.0, 0.1, 0.35),
    "joy": (61, 68, 1.05, 0.48, 0.88),
    "curious": (56, 74, 0.94, 0.8, 0.25),
    "gentle": (47, 38, 0.9, 0.12, 0.44),
    "concern": (43, 57, 0.87, -0.42, -0.25),
}


def performance(
    plan: Any,
    places: dict,
    kit: Any,
    objects: dict,
    events: list,
    xy: list,
    grips: list,
) -> None:
    actor = plan.actor
    for who, place in places.items():
        parts = kit.assets[place.asset].parts
        ids = {p.id for p in parts}
        tags = {g for p in parts for g in p.groups}
        if "eye" not in tags:
            continue
        obj = objects[who]
        for step, event in zip(plan.actions, events):
            start, end = event["start"], event["end"]
            span = end - start
            lead = who == actor
            kind = step.type
            cue = dict(start=start, end=end)
            expression = dict(**cue, ease=min(5, span // 2))
            if kind == "say":
                speaker = step.speaker or actor
                talking = who == speaker
                if not talking and not lead and speaker != actor:
                    continue
                if not talking and span >= 10:
                    obj["plays"].append(
                        dict(
                            action="kae-blink",
                            start=start + span // 2 - 3,
                            end=start + span // 2 + 3,
                        )
                    )
                if "pupil" in tags:
                    direction = (
                        1
                        if (xy[start - 1][0] if lead else place.position[0])
                        < (
                            places[speaker].position[0]
                            if speaker != actor
                            else xy[start - 1][0]
                        )
                        else -1
                    )
                    expression.update(
                        gaze_x=0.56 * direction if not talking else 0.21,
                        gaze_z=0.16 if talking else -0.12,
                    )
                if tags & {"browL", "browR"}:
                    expression.update(brow=MOODS[step.mood][3] if talking else 0.35)
                turn = 4 if talking else -7
                cue.update(turn=turn, bend=2 if talking else 4)
            elif lead and kind == "walk_to":
                a, b = xy[start - 1], xy[end - 1]
                cue["turn"] = (
                    max(-48, min(48, degrees(atan2(b[0] - a[0], abs(b[1] - a[1])))))
                    if dist(a, b) > 1e-6
                    else 0
                )
            elif lead and kind == "pick_up":
                g = next(
                    g for g in grips if g["prop"] == step.target and g["start"] == start
                )
                side = "R" if g["part"] == "armR" else "L"
                cue.update(bend=14, lower=0.085, turn=9 if side == "R" else -9)
                if all(k + side in ids for k in ("upper", "fore", "arm")):
                    target = list(places[step.target].position)
                    target[2] += 0.06 * place.size
                    cue.update(hand=side, target=target)
                if "pupil" in tags:
                    expression.update(gaze_z=-0.68)
            elif kind == "give" and (lead or who == step.to):
                cue.update(bend=6, turn=10 if lead else -10)
                if "pupil" in tags:
                    expression.update(gaze_z=-0.48)
            else:
                continue
            if len(expression) > 3:
                obj.setdefault("expressions", []).append(expression)
            if "hip" in ids:
                obj.setdefault("gestures", []).append(cue)
        if "upperL" in ids and not obj.get("gestures"):
            obj["gestures"] = [dict(start=1, end=len(xy))]


def camera_track(plan: Any, places: dict, kit: Any, xy: list, events: list) -> dict:
    actors = [
        k
        for k, p in places.items()
        if any("eye" in t.groups for t in kit.assets[p.asset].parts)
    ]

    def location(k: str, f: int) -> list:
        return xy[f - 1] if k == plan.actor else places[k].position[:2]

    keys = {}
    for step, event in zip(plan.actions, events):
        first, last = event["start"], event["end"]
        who = getattr(step, "speaker", None) or plan.actor
        for f in [first, last] if step.type != "walk_to" else range(first, last + 1):
            focus = location(who, f)
            centers = [location(k, f) for k in actors] or [focus]
            left = min(p[0] for p in centers)
            right = max(p[0] for p in centers)
            x = 0.7 * (left + right) / 2 + 0.3 * focus[0]
            y = min(p[1] for p in centers)
            height = max(
                [places[k].size * 2.88 + places[k].position[2] for k in actors] or [2.5]
            )
            width = max(2 * (max(x - left, right - x) + 0.88), height * 16 / 9 * 1.18)
            lens = 54 if step.type == "say" else 43 if step.type == "walk_to" else 49
            if step.type == "say":
                # Gradual push toward the speaker while keeping both eyelines visible.
                u = (f - first) / max(1, last - first)
                width *= 1.05 - 0.155 * u
                x += (0.17 if who != plan.actor else -0.17) * u
            distance = width * lens / 36
            yaw = 0.08 if who == plan.actor else -0.08
            z = height * 0.49
            keys[f] = dict(
                position=[
                    x + yaw * distance,
                    y - distance,
                    z + (0.75 if step.type == "pick_up" else 0.38),
                ],
                target=[x, y, z],
                lens_mm=lens,
            )
    return keys

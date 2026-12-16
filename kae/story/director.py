"""Beat-aware camera, face, reach and reaction cues for editable plans."""

from math import atan2, degrees, dist
from typing import Any, TYPE_CHECKING

if TYPE_CHECKING:
    from . import Kit
    from .plan import Place, Plan

# eSpeak pitch and range, speaking-rate ratio, brow, smile
MOODS = {
    "neutral": (50, 50, 1.0, 0.1, 0.35),
    "joy": (61, 68, 1.05, 0.48, 0.88),
    "curious": (56, 74, 0.94, 0.8, 0.25),
    "gentle": (47, 38, 0.9, 0.12, 0.44),
    "concern": (43, 57, 0.87, -0.42, -0.25),
}


def conversation(
    plan: "Plan", places: dict[str, "Place"], kit: "Kit", xy: list, lines: list[dict]
) -> dict[int, tuple[int, str, str | None, int]]:
    cast = [
        name
        for name, place in places.items()
        if any("eye" in p.groups for p in kit.assets[place.asset].parts)
    ]
    turns = {}
    for index, (step, line) in enumerate(
        zip((step for step in plan.actions if step.type == "say"), lines)
    ):
        speaker, start = line["actor"], line["start"]

        def position(name: str) -> list:
            return xy[start - 1] if name == plan.actor else places[name].position[:2]

        listener = step.listener
        if listener is None:
            if speaker != plan.actor and plan.actor in cast:
                listener = plan.actor
            else:
                listener = min(
                    (name for name in cast if name != speaker),
                    key=lambda name: (dist(position(speaker), position(name)), name),
                    default=None,
                )
        turns[start] = (line["end"], speaker, listener, index)
    return turns


def performance(
    plan: Any,
    places: dict,
    kit: Any,
    objects: dict,
    events: list,
    xy: list,
    grips: list,
    lines: list,
) -> None:
    actor = plan.actor
    turns = conversation(plan, places, kit, xy, lines)
    for who, place in places.items():
        parts = kit.assets[place.asset].parts
        ids = {p.id for p in parts}
        tags = {g for p in parts for g in p.groups}
        if "eye" not in tags:
            continue
        obj = objects[who]
        last_reaction = -24
        reactions = 0
        for step, event in zip(plan.actions, events):
            start, end = event["start"], event["end"]
            span = end - start
            lead = who == actor
            kind = step.type
            cue = dict(start=start, end=end)
            expression = dict(**cue, ease=min(5, span // 2))
            if kind == "say":
                spoken_end, speaker, listener, index = turns[start]
                talking = who == speaker
                if not talking and who != listener:
                    continue
                partner = listener if talking else speaker
                span = spoken_end - start
                if partner:
                    obj.setdefault("controls", {}).setdefault("looks", []).append(
                        dict(
                            start=start,
                            end=end,
                            target=partner,
                            ease=min(5, (end - start) // 2),
                            yaw=32,
                            pitch=13,
                        )
                    )
                # Put the speaking accent inside the line. Delay the listener's
                # response, leaving the first part of the line for eye contact.
                first = start + span * (1 + index % 3) // 8
                last = spoken_end
                bend, brow = 2 + abs(MOODS[step.mood][3]) * 5, MOODS[step.mood][3]
                if not talking:
                    first = start + span * (3 + reactions % 3) // 6
                    last = min(end, first + 14)
                    bend = (7, 3, 5)[reactions % 3]
                    brow = (0.36, 0.18, 0.49)[reactions % 3]
                    if first + 6 <= last and first >= last_reaction + 24:
                        obj["plays"].append(
                            dict(action="kae-blink", start=first, end=first + 6)
                        )
                        last_reaction = first
                    reactions += 1
                if last - first < 2:
                    continue
                cue.update(start=first, end=last, bend=bend)
                if talking and plan.camera == "coverage" and last - first >= 12:
                    occupied = {
                        grip["part"]
                        for grip in grips
                        if grip["actor"] == who
                        and grip["start"] <= last
                        and grip["end"] >= first
                    }
                    side_order = "RL" if index % 2 == 0 else "LR"
                    for side in side_order:
                        arm = "arm" + side
                        if arm in occupied or not all(
                            part + side in ids for part in ("upper", "fore", "arm")
                        ):
                            continue
                        palm = next(part for part in parts if part.id == arm)
                        x, y, z = place.position
                        if lead:
                            x, y = xy[start - 1]
                        a, b, c = palm.transform.position
                        lift = 0.17 + 0.11 * max(0.0, MOODS[step.mood][4])
                        cue.update(
                            hand=side,
                            target=[
                                x
                                + (a + (0.055 if side == "R" else -0.055)) * place.size,
                                y + (b - 0.11) * place.size,
                                z + (c + lift) * place.size,
                            ],
                        )
                        break
                expression = dict(
                    start=first, end=last, ease=min(5, (last - first) // 2)
                )
                if "pupil" in tags and partner:
                    x = xy[start - 1][0] if lead else place.position[0]
                    target_x = (
                        xy[start - 1][0]
                        if partner == actor
                        else places[partner].position[0]
                    )
                    delta = target_x - x
                    expression.update(gaze_x=max(-0.45, min(0.45, delta * 0.45)))
                if tags & {"browL", "browR"}:
                    expression.update(brow=brow)
                    if talking and plan.camera == "coverage":
                        expression.update(frown=0.28 if step.mood == "concern" else 0.0)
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

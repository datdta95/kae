"""Author a woodland kit and three short, bilingual plans as CLI input files."""

from pathlib import Path
import json
from math import sin, cos, tau
from typing import Any


def garden() -> dict:
    kit = json.loads(Path(__file__).with_name("workshop.json").read_text())
    kit.update(id="orchard", name="The apple orchard")
    colors = {
        "grass": [0.62, 0.82, 0.39],
        "sage": [0.4, 0.72, 0.52],
        "mist": [0.52, 0.8, 0.72],
        "cream": [1, 0.94, 0.74],
        "bark": [0.56, 0.31, 0.14],
        "butter": [1, 0.8, 0.17],
    }
    kit["materials"].extend(
        dict(id=k, color=v, roughness=0.88) for k, v in colors.items()
    )
    assets = kit["assets"]

    def ball(name: str, mat: str, pos: list, size: list) -> dict:
        return dict(
            kind="solid",
            id=name,
            primitive="sphere",
            material_id=mat,
            groups=[],
            transform=dict(position=pos, scale=size),
        )

    floor = assets["lawn"]["parts"][0]
    floor["material_id"] = "grass"
    floor["transform"]["scale"] = [36, 30, 0.2]
    assets["ridge"] = dict(
        parts=[
            ball("hill", "mist", [0, 0, -0.18], [7, 4, 4.2]),
            ball("bank", "sage", [1.6, -1, -0.27], [5, 3, 3.3]),
        ]
    )
    trunk = assets["tree"]["parts"][0]
    trunk["material_id"] = "bark"
    assets["tree"]["parts"] = [
        trunk,
        ball("crown", "leaf", [0, 0, 1.38], [1.24, 1.05, 1.75]),
        ball("bud", "sage", [0.44, -0.1, 1.53], [0.88, 0.76, 1.12]),
        ball("top", "grass", [-0.18, -0.16, 1.91], [0.99, 0.87, 0.98]),
    ]
    bloom = assets["flower"]["parts"]
    bloom[1:] = [ball("center", "butter", [0, -0.05, 0.31], [0.09, 0.065, 0.09])]
    for i in range(6):
        a = i * tau / 6
        bloom.append(
            ball(
                f"petal{i}",
                "cream",
                [0.079 * cos(a), 0, 0.31 + 0.079 * sin(a)],
                [0.109, 0.081, 0.109],
            )
        )
    assets["slice"] = dict(
        parts=[
            ball("peel", "ruby", [0, 0, 0], [0.224, 0.147, 0.24]),
            ball("flesh", "cream", [0, -0.056, 0], [0.198, 0.063, 0.211]),
            ball("seed", "bark", [0, -0.085, 0.01], [0.031, 0.019, 0.057]),
        ]
    )
    return kit


def plans(lang: str) -> list[dict]:
    def say(who: str, mood: str, en: str, vi: str, pause: int = 9) -> dict:
        return dict(
            type="say",
            speaker=who,
            language=lang,
            text=vi if lang == "vi" else en,
            mood=mood,
            speed=139 if who == "Pip" else 127,
            pitch=(64 if who == "Pip" else 39)
            + dict(joy=6, concern=-6, curious=4, gentle=0)[mood],
            pause=pause,
        )

    def look(target: str) -> dict:
        return dict(type="look_at", target=target, frames=22)

    beats = [
        [
            dict(type="walk_to", target="table", stop=0.83),
            look("apple"),
            say(
                "Pip",
                "joy",
                "Mia! Look what I found!",
                "Mi ơi! Xem tớ tìm thấy gì này!",
            ),
            say(
                "Mia",
                "curious",
                "A red apple! Is it for our picnic?",
                "Một quả táo đỏ! Để mình ăn trưa à?",
            ),
            look("Mia"),
            say(
                "Pip",
                "concern",
                "Yes. But there's only one.",
                "Ừ. Nhưng chỉ có một quả thôi.",
                15,
            ),
        ],
        [
            look("apple"),
            say(
                "Mia",
                "gentle",
                "You found it. You can have it.",
                "Cậu tìm thấy mà. Cậu ăn đi.",
            ),
            say(
                "Pip",
                "concern",
                "But then, what will you eat?",
                "Thế còn cậu ăn gì?",
                15,
            ),
            look("Mia"),
            say(
                "Mia",
                "curious",
                "What if we split it down the middle?",
                "Hay là mình chia đôi quả táo nhé?",
            ),
            say(
                "Pip",
                "joy",
                "Two halves! One for each of us!",
                "Hai nửa! Mỗi đứa một nửa!",
                14,
            ),
        ],
        [
            dict(type="pick_up", target="right", frames=36),
            say("Pip", "gentle", "This half is for you.", "Nửa này của cậu."),
            dict(type="give", object="right", to="Mia", frames=32),
            say(
                "Mia",
                "joy",
                "Thank you! And that half is yours.",
                "Cảm ơn nhé! Nửa kia của cậu đấy.",
            ),
            dict(type="pick_up", target="left", frames=34),
            look("Mia"),
            say(
                "Pip",
                "curious",
                "Ready for a crunchy bite?",
                "Sẵn sàng cắn một miếng chưa?",
            ),
            say(
                "Mia",
                "joy",
                "Together! One, two, three!",
                "Cùng ăn nhé! Một, hai, ba!",
                16,
            ),
        ],
    ]
    result = []
    for i, actions in enumerate(beats, 1):
        objects: dict[str, Any] = {}

        def put(
            key: str, asset: str, x: float, y: float, z: float = 0, size: float = 1
        ) -> None:
            objects[key] = dict(asset=asset, position=[x, y, z], size=size)

        put("Pip", "pipkin", -3 if i == 1 else -0.83, 0)
        put("Mia", "maple", 0.79, 0, 0, 1.07)
        put("ground", "lawn", 0, 0)
        put("table", "table", 0, 0)
        if i < 3:
            put("apple", "apple", -0.11, -0.19, 0.92)
        else:
            put("left", "slice", -0.29, -0.2, 0.90)
            put("right", "slice", 0.06, -0.18, 0.90)
        for j, (x, y, scale) in enumerate(
            [
                (-4, 2, 1.56),
                (-2.7, 3.1, 1.1),
                (-1.9, 3.8, 0.8),
                (2.15, 2.4, 1.23),
                (3.6, 2, 1.8),
                (0.45, 6, 0.76),
            ]
        ):
            put(f"oak{j}", "tree", x, y, 0, scale)
        for j, x in enumerate([-2.6, -2.3, -1.96, 1.9, 2.15, 2.49]):
            put(
                f"petal{j}",
                "flower",
                x,
                -0.74 + 0.29 * (j % 3),
                0,
                0.72 + 0.26 * (j % 3),
            )
        result.append(
            dict(
                schema_version=1,
                id=f"picnic-{lang}-{i}",
                actor="Pip",
                studio=True,
                camera="director",
                score=dict(music=0.13, ambience=0.19, steps=0.4),
                objects=objects,
                environment=[
                    dict(
                        prefix="hill",
                        asset="ridge",
                        position=[-7, 7, 0],
                        step=[5, 0, 0],
                        count=4,
                        size=1.4,
                    ),
                    dict(
                        prefix="daisy",
                        asset="flower",
                        position=[-4, 1.6, 0],
                        step=[0.72, 0, 0],
                        count=11,
                        size=0.67,
                    ),
                ],
                actions=actions,
            )
        )
    return result


def orchard(kit: dict, cast: dict, editions: list[dict]) -> None:
    """Dress the same cast, set and script for the cinematic comparison."""
    cast["cast"][0].update(accessory="scarf", fur=5, hair=5)
    cast["cast"][1].update(accessory="overalls", fur=4, hair=3)

    def shape(name: str, mat: str, pos: list, scale: list, group: str) -> dict:
        return dict(
            kind="solid",
            id=name,
            primitive="sphere",
            material_id=mat,
            groups=[group],
            transform=dict(position=pos, scale=scale),
        )

    assets = kit["assets"]
    for role in ["tree", "flower"]:
        for part in assets[role]["parts"][1:]:
            part["groups"].append("breeze")
    assets["cumulus"] = dict(
        parts=[
            shape(f"puff{i}", "white", [i * 0.75, 0, 0], [1.9, 0.85, h], "cloud")
            for i, h in enumerate((0.54, 1.18, 0.73))
        ]
    )
    assets["reed"] = dict(
        parts=[
            shape(
                f"blade{i}",
                "sage",
                [(i - 1) * 0.071, 0, h / 2],
                [0.064, 0.047, h],
                "breeze",
            )
            for i, h in enumerate((0.15, 0.26, 0.2))
        ]
    )
    assets["brook"] = dict(
        parts=[shape("water", "mint", [0, 0, 0], [15, 1.86, 0.047], "pool")]
    )
    assets["glimmer"] = dict(
        parts=[shape("glint", "cream", [0, 0, 0], [0.43, 0.082, 0.012], "ripple")]
    )
    for item in editions:
        item.update(
            cinema=True,
            camera="coverage",
            voices=dict(
                Pip=dict(variant="f3", pitch_shift=5, pace=1.025),
                Mia=dict(variant="m3", pitch_shift=-4, pace=1.015),
            ),
        )
        item["score"].update(birds=0.24, foley=0.45)
        for line in item["actions"]:
            if line["type"] == "say":
                del line["pitch"]
        item["objects"]["water"] = dict(asset="brook", position=[0, 3.25, 0])
        for prefix, asset, count, position, step in [
            ("sky", "cumulus", 3, [-6, 8, 3.31], [4.2, 0, 0.36]),
            ("sparkle", "glimmer", 9, [-3.9, 2.72, 0.025], [0.85, 0.11, 0]),
            ("grass", "reed", 12, [-3.4, 0.82, 0], [0.53, 0.03, 0]),
        ]:
            item["environment"].append(
                dict(
                    prefix=prefix,
                    asset=asset,
                    count=count,
                    position=position,
                    step=step,
                )
            )


def write(folder: Path, cinematic: bool = False) -> None:
    cast = json.loads(Path(__file__).with_name("cast.json").read_text())
    cast["cast"] = cast["cast"][:2]
    for role in cast["cast"]:
        role.update(face="animal", fur=2, hair=3, fabric="cloth")
    cast["cast"][0].update(coat=[1, 0.92, 0.8], outfit=[0.12, 0.65, 0.69])
    cast["cast"][1].update(outfit=[0.96, 0.44, 0.18])
    kit = garden()
    editions = plans("en") + plans("vi")
    if cinematic:
        orchard(kit, cast, editions)
    for item in [kit, cast, *editions]:
        with (folder / (item["id"] + ".json")).open("x") as out:
            json.dump(item, out, ensure_ascii=False, indent=2)


def finale(story: dict) -> dict:
    """Author the paired toast on the dialogue clock of the selected dub."""
    story["id"] += "-toast"
    shot = story["shots"][0]
    last = shot["dialogue"][-1]
    objects = shot["objects"]
    objects["left"]["position"][0] = -0.38
    give = shot["grips"][1]["start"]
    for who, side, x in (("Pip", "R", -0.83), ("Mia", "L", 0.79)):
        cues = objects[who]["gestures"]
        for cue in cues:
            if cue["start"] == give:
                cue.update(
                    hand=side, target=[-0.14 if who == "Pip" else 0.14, -0.35, 1.14]
                )
            if (
                who == "Pip"
                and give < cue["start"]
                and cue.get("hand")
                and cue.get("lower")
            ):
                cue["target"][0] = -0.38
            if who == "Pip" and 36 < cue["start"] < give:
                cue.update(hand="R", target=[-0.23, -0.38, 1.19])
        cues[:] = [c for c in cues if c["start"] < last["start"]]
        cues.append(
            dict(
                start=last["start"] + int(0.38 * (last["end"] - last["start"])),
                end=shot["frames"],
                hand=side,
                target=[x * 0.61, -0.46, 1.38],
                bend=4,
            )
        )
    key = shot["movie"]["camera_keys"][-1]
    key.update(position=[0, -6.8, 1.92], target=[0, 0, 1.67])
    return story


def angle(story: dict) -> dict:
    """Frame Mia's idea across Pip's shoulder, then cut back to both friends."""
    shot = story["shots"][0]
    start = shot["dialogue"][2]["start"]
    end = shot["dialogue"][3]["start"]
    for look in shot["objects"]["Mia"]["controls"]["looks"]:
        if look["start"] == start:
            look["yaw"] = 62
    for key in shot["movie"]["camera_keys"]:
        if start <= key["frame"] < end:
            distance = 6.35 - 0.24 * (key["frame"] - start) / (end - start)
            key.update(
                position=[0.21 - distance * 0.74, -distance * 0.673, 1.995],
                target=[0.21, 0, 1.73],
                lens_mm=43,
            )
    story["id"] += "-angle"
    return story


if __name__ == "__main__":
    import sys

    if sys.argv[1] == "angle":
        json.dump(angle(json.load(sys.stdin)), sys.stdout, ensure_ascii=False)
    elif sys.argv[1] == "toast":
        json.dump(finale(json.load(sys.stdin)), sys.stdout, ensure_ascii=False)
    else:
        write(Path(sys.argv[1]), "--cinema" in sys.argv[2:])

"""Turn a direction plan into a short KAE episode with two birds and a parcel."""

import hashlib
import json
import sys
from math import sin
from pathlib import Path
from typing import Callable

from moon_birds import Cue, DEFAULT_STYLES, birds
from voices import cli

PALETTE = dict(
    sky="25204e",
    mist="7761ae",
    far="543b81",
    lake="214274",
    teal="157785",
    leaf="4ab896",
    cream="fff5cd",
    sun="ffbd28",
    peach="ff784e",
    pink="ff8795",
    eye="110e2d",
    blue="44cdec",
    wing="168ebe",
    red="d3375a",
    white="ffffff",
    ribbon="ffcf49",
    plum="8d295c",
)


def stage(part: Callable) -> None:
    part("sky", 0, 6, 2, 30, 0.5, 22, kind="box")
    for i in range(9):
        part("far", i * 1.6 - 6, 3, -0.5, 4, 1, 4.1 + 1.25 * sin(i * 1.64))
        part("lake", i * 1.7 - 6, 2, -0.55, 3.5, 1, 3.1 + 0.6 * sin(i * 2))
    part("teal", 0, 0, -0.61, 14, 5, 2.08)
    for i in range(-8, 9):
        x = i * 0.71
        z = 2.93 + 0.035 * i * i
        part("eye", x, 2, z, 0.738, 0.055, 0.045, angle=-5.6 * i, kind="box")
        part("eye", x, 1.98, z - 0.1, 0.082, 0.08, 0.25, kind="box")
        part(
            ("pink", "ribbon", "cream", "leaf")[i % 4],
            x,
            1.98,
            z - 0.32,
            0.29,
            0.29,
            0.396,
        )
        part("cream", x - 0.044, 1.843, z - 0.275, 0.048, 0.04, 0.085)
    for side in [-1, 1]:
        for i in range(6):
            part(
                ("leaf", "lake", "teal")[i % 3],
                side * (3 + i * 0.21),
                -0.62,
                0.34 + 0.13 * i,
                0.36,
                0.24,
                0.91 + 0.2 * i,
                side * (i * 15 - 33),
            )
        for i in range(4):
            part(
                "ribbon",
                side * (2.8 + i * 0.28),
                -1.2,
                0.24 + 0.115 * i,
                0.092,
                0.098,
                0.095,
            )


def shot(samples: dict) -> tuple[dict, dict, dict]:
    actors, props = samples["actors"], samples["props"]
    if len(actors) != 2 or len(props) != 1:
        raise ValueError("The parcel stage needs two actors and one prop")
    path = next(iter(props.values()))
    frames = len(path)
    objects, tracks = [], []

    def part(
        mat: str,
        x: float,
        y: float,
        z: float,
        w: float,
        d: float,
        h: float,
        angle: float = 0,
        move: Callable | None = None,
        kind: str = "sphere",
    ) -> None:
        def transform(f: int) -> dict:
            dx, dy, dz, rotation, sx, sz = move(f) if move else (0, 0, 0, 0, 1, 1)
            return dict(
                position=[x + dx, y + dy, z + dz],
                scale=[w * sx, d, h * sz],
                rotation_deg=[0, angle + rotation, 0],
            )

        key = f"piece{len(objects)}"
        objects.append(
            dict(
                id=key,
                kind="solid",
                primitive=kind,
                material_id=mat,
                transform=transform(1),
            )
        )
        if move:
            tracks.append(
                dict(
                    object_id=key,
                    keyframes=[
                        dict(frame=f, transform=transform(f))
                        for f in range(1, frames + 1)
                    ],
                )
            )

    stage(part)
    cues = {}
    for side, name in zip(
        (-1, 1), sorted(actors, key=lambda key: (actors[key][0]["x"], key))
    ):
        x0 = DEFAULT_STYLES[side].position[0]
        cues[side] = [
            Cue(
                i,
                row["x"] - x0,
                row["z"],
                row["look_x"],
                row["look_z"],
                "happy" if row["z"] > 0.2 else "neutral",
                row["wing"],
            )
            for i, row in enumerate(actors[name], 1)
        ]
    birds(part, {-1: [0.0] * frames, 1: [0.0] * frames}, cues=cues)

    def carry(frame: int) -> tuple:
        x, z = path[frame - 1]
        return x, 0, z, 0, 1, 1

    part("red", 0, -0.69, 0, 0.46, 0.39, 0.39, move=carry, kind="box")
    part("plum", 0, -0.69, 0.13, 0.48, 0.40, 0.06, move=carry, kind="box")
    part("pink", 0, -0.69, 0.19, 0.52, 0.43, 0.103, move=carry, kind="box")
    part("ribbon", 0, -0.69, 0.018, 0.092, 0.45, 0.459, move=carry, kind="box")
    for side in (-1, 1):
        part(
            "ribbon", side * 0.084, -0.695, 0.281, 0.114, 0.123, 0.222, side * 55, carry
        )
    materials = [
        dict(id=k, color=[int(v[i : i + 2], 16) / 255 for i in (0, 2, 4)])
        for k, v in PALETTE.items()
    ]
    scene = dict(
        schema_version=2,
        id="lights",
        name="Đêm hội",
        materials=materials,
        objects=objects,
        studio=dict(light="paint", performance="fast", exposure=0.5),
    )
    clip = dict(
        schema_version=2,
        id="pass",
        name="Tặng quà",
        scene_id="lights",
        duration_frames=frames,
        tracks=tracks,
    )
    movie = dict(
        camera=dict(position=[0, -9.44, 2.24], target=[0, 0, 1.49], lens_mm=47),
        background=[0.1, 0.1, 0.2],
    )
    return scene, clip, dict(clip="pass", count=frames, movie=movie)


def main(path: Path) -> None:
    plan = json.loads(path.read_text(encoding="utf-8"))
    samples = cli("direction", "compile", data=plan)
    scene, clip, settings = shot(samples)
    sounds = [("bells.wav", 1, 0.18, True)]
    for action in plan["actions"]:
        if action["kind"] in {"pick_up", "receive"}:
            sounds.append(("ding.wav", action["end"], 0.29, False))
    audio = [
        dict(
            file=f,
            start_frame=start,
            gain=g,
            loop=loop,
            sha256=hashlib.sha256(Path(f).read_bytes()).hexdigest(),
        )
        for f, start, g, loop in sounds
    ]
    timeline = dict(schema_version=1, shots=[settings], audio=audio)
    name = "parcel"
    cli("schema", "validate", "timeline", data=timeline)
    project = cli("project", "create", name)
    for rev, (kind, data) in enumerate([("scene", scene), ("animation", clip)], 1):
        cli(
            "project",
            "add-" + kind,
            name,
            "--id",
            project["project_id"],
            "--revision",
            str(rev),
            data=data,
        )
    cli("project", "validate", name)
    cli("project", "inspect-timeline", name, data=timeline)
    ep = cli(
        "episode",
        "add",
        name,
        data=dict(schema_version=1, id=name, name="Món quà đêm hội", timeline=timeline),
    )
    print(
        json.dumps(
            dict(
                episode=ep,
                package=cli("episode", "pack", name),
                job=cli("queue", "add", name),
            ),
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main(Path(sys.argv[1]))

"""One drop of water. Three independent sets, one pair of performers."""

from __future__ import annotations

import hashlib
from math import cos, radians, sin, pi
from pathlib import Path
from typing import Callable
from moon_birds import Cue, birds, smooth
from moon_stage import envelope
from voices import cli

COUNT = 64
SETS = ("dune", "falls", "meadow")
LINES = (("thirst.wav", 7, -1), ("catch.wav", 8, 1), ("bloom.wav", 21, -1))
PALETTE = dict(
    peach="ff784e",
    red="d3375a",
    pink="ff8795",
    eye="110e2d",
    blue="44cdec",
    wing="168ebe",
    cream="fff5cd",
    white="ffffff",
    sun="ffb420",
    sand="efa95b",
    clay="c56349",
    rock="295776",
    deep="0c535c",
    grass="79c945",
    leaf="219658",
    mint="85eac2",
    sky="87deff",
    apricot="ffda91",
    pool="0caada",
    foam="bcffff",
    plum="762948",
    petal="ff4973",
    gold="fce45c",
)


def acting(index: int) -> dict[int, list[Cue]]:
    tracks = {}
    for side in (-1, 1):
        inward = -side

        def key(
            f: int, x: float, z: float, look: float, up: float, mood: str, wing: float
        ) -> Cue:
            return Cue(f, x * inward, z, look * inward, up, mood, wing)

        if index == 0:
            track = [
                key(1, 0, 0, 0.7, 0, "neutral", 0),
                key(13, 0.12, 0.09, 1, -1, "surprise", 26),
                key(27, 0.19, 0, 1, -1, "sad", -6),
                key(43, 0.2, 0.01, 1, 0.3, "sad", 0),
                key(56, 0.12, 0.16, 1, 0.6, "happy", 36),
                key(64, 0.08, 0, 1, 0, "neutral", 6),
            ]
        elif index == 1:
            send = side == 1
            track = [
                key(1, 0, 0, -0.3 if send else 1, 1, "surprise", 12),
                key(16, 0.05, 0.1, 0.2 if send else 1, 0.12, "neutral", 0),
                key(25, 0.18, 0.42 if send else 0, 1, 0.5, "happy", 47 if send else 6),
                key(36, 0.23, 0.06, 1, 1, "surprise", 24),
                key(47, 0.12, 0 if send else 0.25, 1, 0.2, "happy", 12 if send else 48),
                key(64, 0, 0, 1, 0, "happy", 2),
            ]
        else:
            track = [
                key(1, 0, 0, 1, 0, "neutral", 25),
                key(15, 0.09, 0.03, 1, -1, "surprise", 0),
                key(28, 0, 0.06, 1, 0.5, "surprise", 14),
                key(38, -0.07, 0, 1, 1, "happy", 0),
                key(46 + side * 2, -0.11, 0.47, 1, 1, "happy", 58),
                key(56, -0.11, 0, 1, 0.1, "happy", 4),
                key(64, -0.11, 0.03, 1, 0.12, "happy", 15),
            ]
        tracks[side] = track
    return tracks


def drop(index: int, f: int) -> tuple[float, float, float]:
    if index == 1:
        fall = smooth(f, 1, 17)
        t = smooth(f, 20, 48)
        return 0.84 - 0.41 * fall - 0.86 * t, 3.36 - 2.33 * fall + 1.43 * sin(pi * t), 1
    t = smooth(f, 1, 15)
    return (
        -0.43 * (1 - t),
        1.03 + 0.47 * sin(t * pi) - 0.52 * t,
        1 - 0.999 * smooth(f, 14, 19),
    )


def set_pieces(part: Callable, index: int) -> None:
    dry = index == 0
    part("apricot" if dry else "sky", 0, 6, 2, 30, 0.3, 17, kind="box")
    if index != 1:
        part("gold", -3.14, 4, 3.47, 1.18, 0.3, 1.18)
        for x, z in [(2.55, 3.25), (-2.9, 2.97), (4.75, 2.36)]:
            for j in (-1, 0, 1):
                part(
                    "cream" if dry else "white",
                    x + j * 0.46,
                    3.7,
                    z + 0.11 * (j == 0),
                    1.2,
                    0.32,
                    0.33 + 0.31 * (j == 0),
                )
        for j in range(7):
            part(
                "clay" if dry else "leaf",
                j * 1.65 - 5,
                3,
                -0.5,
                4.3,
                1,
                4.7 + 1.3 * cos(j * 2),
            )
            part(
                "sand" if dry else "mint",
                j * 1.65 - 5,
                1.8,
                -0.55,
                3.4,
                0.8,
                3.45 + sin(j * 1.8),
            )
    else:
        for j in range(-5, 6):
            h = 3.5 + 0.4 * cos(3 * j)
            part("rock", j, 3, h / 2, 1.8, 1.6, h + 1)
            part("deep", j, 2.85, h, 2, 1.5, 0.86)
        for j in range(9):
            part(
                "pool" if j % 3 else "foam",
                0.05 + j * 0.21,
                1.97,
                1.9,
                0.28,
                0.24,
                4.28,
            )
        for j in range(12):
            part("foam", -0.55 + j * 0.26, 1.62, 0.58 + 0.09 * sin(j), 0.65, 0.51, 0.55)
        part("pool", 0, 1.2, 0.25, 14, 2.3, 0.72)
    part(["sand", "deep", "grass"][index], 0, 0, -0.57, 12, 5, 2.05)
    for side in (-1, 1):
        for i in range(5):
            part(
                ("clay" if dry else ("leaf", "deep", "grass")[i % 3]),
                side * (2.19 + 0.27 * i),
                -0.6,
                0.39 + 0.12 * i,
                0.4,
                0.4,
                1 + 0.22 * i,
                side * (i * 18 - 29),
            )
        for i in range(4):
            part(
                "cream" if dry else "gold",
                side * (1.96 + 0.28 * i),
                -1.1,
                0.29 + 0.055 * i,
                0.14,
                0.1,
                0.13,
            )
    if index != 1:
        part("clay", 0, -0.72, 0.42, 1.12, 0.62, 0.29)

        def growth(f: int) -> float:
            return 0 if dry else smooth(f, 15, 36)

        def stem(f: int) -> tuple:
            t = growth(f)
            return 0, 0, 0.47 * t, 0, 1, 1 + 1.88 * t

        part("leaf", 0, -0.76, 0.72, 0.095, 0.095, 0.5, move=stem)
        for sign in (-1, 1):

            def leaf(f: int, s: int = sign) -> tuple:
                t = growth(f)
                return (
                    s * 0.06 * t,
                    0,
                    0.43 * t,
                    -s * 57 * t,
                    1 + 0.24 * t,
                    1 + 0.23 * t,
                )

            part(
                "deep" if dry else "leaf",
                sign * 0.193,
                -0.8,
                0.77,
                0.207,
                0.121,
                0.49,
                sign * 122,
                leaf,
            )
        if not dry:
            for i in range(8):

                def petal(f: int, j: int = i) -> tuple:
                    a = radians(45 * j)
                    k = 0.001 + smooth(f, 26 + j, 42 + j)
                    return (
                        0.36 * sin(a) * k,
                        0,
                        0.94 * growth(f) + 0.36 * cos(a) * k,
                        0,
                        k,
                        k,
                    )

                part(
                    "petal" if i % 2 else "pink",
                    0,
                    -0.85,
                    0.97,
                    0.34,
                    0.102,
                    0.65,
                    45 * i,
                    petal,
                )

            def center(f: int) -> tuple:
                k = 0.001 + smooth(f, 25, 37)
                return 0, 0, 0.94 * growth(f), 0, k, k

            part("sun", 0, -0.95, 0.97, 0.56, 0.19, 0.56, move=center)
            for s in (-1, 1):
                part("eye", 0.096 * s, -1.045, 0.99, 0.05, 0.03, 0.083, move=center)
    if index > 0:

        def water(f: int) -> tuple:
            x, z, k = drop(index, f)
            return x, 0, z, 0, k, k

        part("pool", 0, -1.13, 0, 0.36, 0.24, 0.46, move=water)
        part("white", -0.055, -1.24, 0.064, 0.079, 0.036, 0.106, move=water)


def shot(index: int) -> tuple[dict, dict, dict]:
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
                        for f in range(1, COUNT + 1)
                    ],
                )
            )

    set_pieces(part, index)
    levels = {s: [0.0] * COUNT for s in (-1, 1)}
    filename, start, speaker = LINES[index]
    values = envelope(Path(filename))
    if start - 1 + len(values) > COUNT:
        raise ValueError("Voice exceeds shot")
    levels[speaker][start - 1 : start - 1 + len(values)] = values
    birds(part, levels, cues=acting(index))
    scene_id = SETS[index]
    materials = [
        dict(id=k, color=[int(v[i : i + 2], 16) / 255 for i in (0, 2, 4)])
        for k, v in PALETTE.items()
    ]
    scene = dict(
        schema_version=2,
        id=scene_id,
        name=scene_id,
        materials=materials,
        objects=objects,
        studio=dict(light="paint", performance="fast", exposure=0.38),
    )
    clip = dict(
        schema_version=2,
        id="act" + scene_id,
        scene_id=scene_id,
        name=scene_id,
        duration_frames=COUNT,
        tracks=tracks,
    )

    def cam(dist: float, target: float) -> dict:
        return dict(position=[0, -dist, 2.05], target=[0, 0, target], lens_mm=47)

    start_cam = [(9.5, 1.55), (9.15, 1.69), (7.61, 1.39)][index]
    end_cam = [(7.9, 1.34), (8.45, 1.51), (9.65, 1.59)][index]
    movie = dict(
        camera=cam(*start_cam),
        camera_keys=[dict(frame=COUNT, transition="smoother", **cam(*end_cam))],
        background=[0.4, 0.71, 0.89],
    )
    return scene, clip, dict(clip=clip["id"], count=COUNT, movie=movie)


def main() -> None:
    name = "raindrop"
    project = cli("project", "create", name)
    shots = []
    for i in range(len(SETS)):
        scene, clip, settings = shot(i)
        for revision, (kind, obj) in enumerate(
            [("scene", scene), ("animation", clip)], 2 * i + 1
        ):
            cli(
                "project",
                "add-" + kind,
                name,
                "--id",
                project["project_id"],
                "--revision",
                str(revision),
                data=obj,
            )
        shots.append(settings)
    sounds = [
        (filename, i * COUNT + start, 0.88)
        for i, (filename, start, _) in enumerate(LINES)
    ]
    sounds.extend(
        [("bells.wav", 1, 0.14), ("ding.wav", 112, 0.21), ("ding.wav", 160, 0.31)]
    )
    audio = [
        dict(
            file=f,
            start_frame=start,
            gain=g,
            loop=f == "bells.wav",
            sha256=hashlib.sha256(Path(f).read_bytes()).hexdigest(),
        )
        for f, start, g in sounds
    ]
    timeline = dict(schema_version=1, shots=shots, audio=audio)
    cli("project", "validate", name)
    cli("project", "inspect-timeline", name, data=timeline)
    ep = cli(
        "episode",
        "add",
        name,
        data=dict(schema_version=1, id=name, name="Một giọt nước", timeline=timeline),
    )
    print(ep, flush=True)
    print(cli("episode", "pack", name), flush=True)
    print(cli("queue", "add", name))


if __name__ == "__main__":
    main()

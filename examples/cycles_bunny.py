"""Short Cycles lighting and device test with Bunny and the Little Star."""

import argparse
import json
from math import sin, cos, pi, tau
from pathlib import Path
from typing import Callable
from voices import cli


def build(count: int) -> tuple[dict, dict]:
    palette = dict(
        fur="fff5e6",
        ear="ffa3ac",
        ink="2c1a2e",
        shirt="ea4e65",
        nose="ff637c",
        gold="ffb519",
        star="ffdb31",
        night="283468",
        grass="287b75",
        leaf="44b9a4",
        light="fff9ca",
        white="ffffff",
    )
    objects = []
    tracks = []

    def add(
        mat: str,
        x: float,
        y: float,
        z: float,
        w: float,
        d: float,
        h: float,
        angle: float = 0,
        move: Callable | None = None,
    ) -> None:
        name = f"part{len(objects)}"

        def tr(i: int) -> dict:
            dx, dz, a = move(i / (count - 1)) if move else (0, 0, 0)
            return dict(
                position=[x + dx, y, z + dz],
                scale=[w, d, h],
                rotation_deg=[0, angle + a, 0],
            )

        objects.append(
            dict(
                id=name,
                kind="solid",
                primitive="sphere",
                material_id=mat,
                transform=tr(0),
            )
        )
        if move:
            tracks.append(
                dict(
                    object_id=name,
                    keyframes=[
                        dict(frame=i + 1, transform=tr(i)) for i in range(count)
                    ],
                )
            )

    add("night", 0, 5, 2, 48, 1, 32)
    add("grass", 0, 0, -0.62, 18, 12, 1.32)
    for i in range(19):
        r = 0.052 + 0.052 * (i % 3)
        add("light", -5 + i * 0.55, 3, 1.6 + 2.84 * ((i * 17) % 19) / 19, r, r, r)
    for side in (-1, 1):
        for i in range(4):
            add(
                "leaf" if i % 2 else "grass",
                side * (2.1 + i * 0.4),
                0.7,
                0.25 + i * 0.1,
                0.45,
                0.42,
                1.4,
                side * (16 * i - 24),
            )
    x = -0.77
    add("shirt", x, 0, 0.82, 1.23, 0.96, 1.46)
    add("fur", x, 0, 1.91, 1.76, 1.42, 1.56)
    for side in (-1, 1):
        add("fur", x + side * 0.35, -0.19, 0.2, 0.59, 0.73, 0.36)

        def wobble(t: float, s: int = side) -> tuple:
            return s * 0.058 * sin(t * pi), 0, s * 5 * sin(t * pi)

        add("fur", x + side * 0.385, 0, 2.95, 0.46, 0.38, 1.60, side * 13, wobble)
        add("ear", x + side * 0.385, -0.157, 2.97, 0.252, 0.13, 1.24, side * 13, wobble)
        add("ink", x + side * 0.337, -0.657, 1.98, 0.211, 0.139, 0.308)
        add("white", x + side * 0.337 - 0.034, -0.717, 2.046, 0.066, 0.041, 0.079)
        add("ear", x + side * 0.474, -0.594, 1.75, 0.264, 0.074, 0.121)
        add("gold", x + side * 0.155, -0.476, 1.167, 0.32, 0.183, 0.24, side * 21)
    add("nose", x, -0.712, 1.84, 0.206, 0.105, 0.129)
    for j in range(-7, 8):
        t = j / 7
        add("ink", x + t * 0.166, -0.671, 1.637 + 0.072 * t * t, 0.063, 0.061, 0.05)
    add("fur", x - 0.62, -0.04, 0.84, 0.399, 0.42, 0.91, 22)

    def wave(t: float) -> tuple:
        a = pi * (0.45 + 0.16 * sin(t * tau))
        return 0.351 * sin(a), -0.351 * cos(a), -a * 180 / pi

    add("fur", x + 0.49, -0.21, 1.013, 0.38, 0.4, 1.035, 0, wave)

    def float_star(t: float) -> tuple:
        return -0.16 * t, 0.285 * sin(pi * t), 0

    for j in range(5):
        a = tau * j / 5
        add(
            "gold",
            1.21 + 0.408 * sin(a),
            0,
            1.8 + 0.408 * cos(a),
            0.463,
            0.39,
            0.995,
            72 * j,
            float_star,
        )
    add("star", 1.21, -0.104, 1.8, 1.093, 0.54, 1.079, move=float_star)
    for s in (-1, 1):
        add(
            "ink", 1.21 + s * 0.195, -0.359, 1.864, 0.122, 0.099, 0.194, move=float_star
        )
        add(
            "white",
            1.195 + s * 0.195,
            -0.405,
            1.895,
            0.045,
            0.031,
            0.045,
            move=float_star,
        )
        add(
            "ear", 1.21 + s * 0.298, -0.333, 1.736, 0.144, 0.045, 0.069, move=float_star
        )
    for j in range(-5, 6):
        add(
            "ink",
            1.21 + 0.023 * j,
            -0.37,
            1.672 + 0.00198 * j * j,
            0.047,
            0.043,
            0.038,
            move=float_star,
        )
    materials = [
        dict(id=k, color=[int(v[i : i + 2], 16) / 255 for i in (0, 2, 4)])
        for k, v in palette.items()
    ]
    scene = dict(
        schema_version=2,
        id="hill",
        name="Moonlight hill",
        materials=materials,
        objects=objects,
    )
    clip = dict(
        schema_version=2,
        id="wave",
        name="A little wave",
        scene_id="hill",
        fps=24,
        duration_frames=count,
        tracks=tracks,
    )
    return scene, clip


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--device", choices=["auto", "cuda", "cpu"], default="auto")
    parser.add_argument("--samples", type=int, default=8)
    parser.add_argument("--frames", type=int, default=24)
    args = parser.parse_args()
    if not 2 <= args.frames <= 480:
        parser.error("Use 2 to 480 frames")
    scene, clip = build(args.frames)
    lights = [
        dict(position=pos, target=[0, 0, 1.6], power=power, size=size, color=color)
        for pos, power, size, color in [
            ([-3, -4, 5], 555, 4, [1, 0.88, 0.77]),
            ([4, -2, 3], 260, 3, [0.72, 0.85, 1]),
            ([1, 2.4, 5], 720, 3, [0.74, 0.82, 1]),
        ]
    ]
    request = dict(
        camera=dict(position=[0, -10.96, 2.73], target=[0, 0, 1.94], lens_mm=55),
        background=[0.5, 0.54, 0.78],
        cycles=dict(lights=lights, samples=args.samples, device=args.device),
    )
    cli("schema", "validate", "movie", data=request)
    project = cli("project", "create", "bunny")
    for rev, (kind, data) in enumerate([("scene", scene), ("animation", clip)], 1):
        cli(
            "project",
            "add-" + kind,
            "bunny",
            "--id",
            project["project_id"],
            "--revision",
            str(rev),
            data=data,
        )
    cli("project", "validate", "bunny")
    Path("cycles.json").write_text(json.dumps(request, indent=2))
    print(json.dumps(cli("project", "movie", "bunny", "--clip", "wave", data=request)))


if __name__ == "__main__":
    main()

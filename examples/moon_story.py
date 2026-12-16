"""Compose the short Đưa sao về trời using KAE CLI 1.0.0rc1."""

import hashlib
import json
import subprocess
import sys
import wave
from array import array
from math import cos, exp, pi, sin, tau
from pathlib import Path
from typing import Callable

from moon_birds import birds
from moon_stage import envelope, garden


def cli(*args: str, data: dict | None = None) -> dict:
    p = subprocess.run(
        ["kae", *args, "--json"],
        input=json.dumps(data) if data else "",
        capture_output=True,
        text=True,
    )
    Path(
        "moon-" + args[1] + str(len(list(Path().glob("moon-*.log")))) + ".log"
    ).write_text(str(p.returncode) + "\n" + p.stdout + p.stderr)
    if p.returncode:
        sys.exit(p.stdout[:800] + p.stderr[:500])
    return json.loads(p.stdout)["data"]


def smooth(f: float, a: float, b: float) -> float:
    u = max(0, min(1, (f - a) / (b - a)))
    return u * u * (3 - 2 * u)


def main(name: str) -> None:
    colors = dict(
        sky="101538",
        mist="485688",
        honey="ffdb78",
        far="373771",
        lake="164264",
        teal="0d737b",
        leaf="39c6a4",
        cream="fff5cd",
        sun="ffbd28",
        peach="ff784e",
        pink="ff8795",
        eye="110e2d",
        blue="44cdec",
        wing="168ebe",
        red="d3375a",
        light="a9eeff",
        white="ffffff",
    )
    objects = []
    tracks = []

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
        key = "obj" + str(len(objects))

        def tr(f: int) -> dict:
            dx, dy, dz, rot, sx, sz = move(f) if move else (0, 0, 0, 0, 1, 1)
            return dict(
                position=[x + dx, y + dy, z + dz],
                scale=[w * sx, d, h * sz],
                rotation_deg=[0, angle + rot, 0],
            )

        objects.append(
            dict(kind="solid", primitive=kind, material_id=mat, id=key, transform=tr(1))
        )
        if move:
            tracks.append(
                dict(
                    object_id=key,
                    keyframes=[dict(frame=f, transform=tr(f)) for f in range(1, 217)],
                )
            )

    garden(part)
    lines = [("a.wav", 33, -1), ("b.wav", 77, 1), ("c.wav", 174, -1)]
    levels = {side: [0.0] * 216 for side in (-1, 1)}
    for filename, start, side in lines:
        values = envelope(Path(filename))
        if start - 1 + len(values) > 216:
            raise ValueError("Speech extends beyond the film")
        levels[side][start - 1 : start - 1 + len(values)] = values
    birds(part, levels)

    def star(f: int) -> tuple[float, ...]:
        fall = smooth(f, 3, 36)
        up = smooth(f, 130, 177)
        z = (
            3.55
            - 2.69 * fall
            + 0.45 * max(0, sin(pi * (f - 36) / 19)) * (36 < f < 55)
            + 0.07 * sin(f * 0.2)
            + 2.39 * up
            + 0.38 * (smooth(f, 113, 123) - smooth(f, 123, 130))
        )
        k = 1 + 0.1 * sin(f * 0.28) + 0.24 * sin(pi * up)
        return (
            1.22 * (1 - fall) + 0.23 * sin(up * tau),
            -0.8,
            z,
            144 * (fall - up) + 7 * sin(f * 0.14),
            k,
            k,
        )

    for i in range(5):

        def ray(f: int, i: int = i) -> tuple[float, ...]:
            x, y, z, r, k, _ = star(f)
            a = r + i * 72
            return (
                x + 0.199 * k * sin(a * pi / 180),
                y,
                z + 0.199 * k * cos(a * pi / 180),
                a,
                k,
                k,
            )

        part("sun", 0, 0, 0, 0.236, 0.21, 0.59, move=ray)
    part("cream", 0, -0.122, 0, 0.38, 0.18, 0.38, move=star)
    for i in range(10):

        def spark(f: int, i: int = i) -> tuple[float, ...]:
            t = smooth(f, 164, 207)
            a = tau * i / 10
            k = 0.005 + sin(t * pi)
            return (1.48 * t * cos(a), -0.7, 3.22 + 0.81 * t * sin(a), -36 * i, k, k)

        part("cream", 0, 0, 0, 0.065, 0.045, 0.21, move=spark)
    scene = dict(
        schema_version=2,
        id="hill",
        name="Đồi trăng",
        materials=[
            dict(id=m, color=[int(v[i : i + 2], 16) / 255 for i in (0, 2, 4)])
            for m, v in colors.items()
        ],
        objects=objects,
        studio=dict(
            light="paint",
            performance="fast",
            rotation_deg=18,
            shadow=0.0,
            exposure=0.56,
        ),
    )
    clip = dict(
        schema_version=2,
        id="flight",
        scene_id="hill",
        name="Về trời",
        duration_frames=216,
        tracks=tracks,
    )

    def cam(x: float, y: float, z: float, t: float) -> dict:
        return dict(position=[x, y, z], target=[0, 0, t], lens_mm=47)

    shots = [
        dict(
            first=i * 72 + 1,
            count=72,
            clip="flight",
            movie=dict(camera=c, background=[0.08, 0.13, 0.28]),
        )
        for i, c in enumerate(
            [
                cam(0, -11.35, 2.51, 2.03),
                cam(-0.7, -7.46, 1.86, 1.35),
                cam(0.45, -11.4, 2.64, 1.87),
            ]
        )
    ]
    shots[0]["movie"]["camera_keys"] = [
        dict(frame=72, transition="smoother", **cam(0.32, -9.85, 2.29, 1.64))
    ]
    shots[2]["movie"]["camera_keys"] = [
        dict(frame=145, transition="smoother", **cam(0.45, -11.4, 2.64, 1.87)),
        dict(frame=216, transition="smoother", **cam(-0.35, -10.55, 2.48, 1.93)),
    ]
    notes = [
        (0, 76),
        (0.32, 74),
        (0.63, 72),
        (0.96, 67),
        (1.45, 60),
        (1.48, 64),
        (1.53, 67),
        (2.6, 62),
        (3, 55),
        (3.5, 62),
        (4, 64),
        (4.5, 67),
        (5, 69),
        (5.5, 72),
        (5.7, 74),
        (5.9, 76),
        (6.1, 79),
        (6.3, 81),
        (6.5, 84),
        (7, 72),
        (7.04, 76),
        (7.08, 79),
        (8.26, 60),
        (8.29, 67),
        (8.32, 72),
    ]
    pcm = [0.0] * 216000
    for start, n in notes:
        for j in range(min(30000, len(pcm) - int(start * 24000))):
            t = j / 24000
            a = tau * 440 * 2 ** ((n - 69) / 12) * t
            pcm[int(start * 24000) + j] += (
                5200 * min(1, t * 100) * exp(-4 * t) * (sin(a) + 0.21 * sin(2.01 * a))
            )
    with wave.open("score.wav", "wb") as w:
        w.setparams((1, 2, 24000, 0, "NONE", ""))
        w.writeframes(
            array(
                "h", [int(x * min(1, (216000 - i) / 4300)) for i, x in enumerate(pcm)]
            ).tobytes()
        )
    audio = [
        dict(
            file=f,
            start_frame=start,
            gain=g,
            sha256=hashlib.sha256(Path(f).read_bytes()).hexdigest(),
        )
        for f, start, g in [
            ("score.wav", 1, 0.45),
            *((filename, start, 0.88) for filename, start, _ in lines),
        ]
    ]
    ep = dict(
        schema_version=1,
        id=name,
        name="Đưa sao về trời",
        timeline=dict(schema_version=1, shots=shots, audio=audio),
    )
    p = cli("project", "create", name)
    for i, (kind, obj) in enumerate([("scene", scene), ("animation", clip)], 1):
        cli(
            "project",
            "add-" + kind,
            name,
            "--id",
            p["project_id"],
            "--revision",
            str(i),
            data=obj,
        )
    cli("project", "validate", name)
    cli("project", "inspect-timeline", name, data=ep["timeline"])
    cli("episode", "add", name, data=ep)
    cli("episode", "pack", name)
    print(cli("queue", "add", name))


if __name__ == "__main__":
    main(sys.argv[1])

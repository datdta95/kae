"""Build a studio dialogue or a one-turn Scotch yoke via public KAE commands."""

import argparse
import json
from math import cos, sin, tau
from pathlib import Path
import subprocess
import sys

from voices import cli, load


def studio(light: str) -> dict:
    return dict(
        light=light,
        shadow=0.24,
        shadow_direction=[-0.4, -0.5, 0.75],
        cavity="both",
        cavity_ridge=0.62,
        cavity_valley=0.72,
        anti_aliasing=8,
        exposure=0.54,
    )


def mechanism(count: int = 36) -> tuple[dict, dict, dict]:
    """The crank pin's horizontal component drives the slotted frame."""
    palette = {
        "night": "102036",
        "base": "1b3954",
        "steel": "c1d7de",
        "rim": "076782",
        "wheel": "19aeb2",
        "orange": "f17831",
        "brass": "ffcc51",
        "ink": "202b43",
        "white": "edf5e9",
    }
    materials = [
        dict(
            id=k,
            color=[int(h[i : i + 2], 16) / 255 for i in (0, 2, 4)],
            metallic=0.35 if k == "steel" else 0.0,
        )
        for k, h in palette.items()
    ]
    pieces = []
    tracks = []

    def part(name, kind, mat, x, y, z, w, h, depth, motion=None):
        def transform(t):
            dx, dy = (0, 0) if motion is None else motion(t)
            return dict(position=[x + dx, y + dy, z], scale=[w, h, depth])

        pieces.append(
            dict(
                id=name,
                kind="solid",
                primitive=kind,
                material_id=mat,
                transform=transform(0),
            )
        )
        if motion:
            tracks.append(
                dict(
                    object_id=name,
                    keyframes=[
                        dict(frame=i + 1, transform=transform(i * tau / count))
                        for i in range(count)
                    ],
                )
            )

    def disc(name, mat, x, y, z, diameter, depth, motion=None):
        part(name, "cylinder", mat, x, y, z, diameter, diameter, depth, motion)

    def slider(t):
        return 0.7 * cos(t), 0

    def pin(t):
        return 0.7 * cos(t), 0.7 * sin(t)

    part("floor", "box", "night", 0, 0, -0.29, 25, 25, 0.2)
    part("plinth", "box", "base", 0, 0, -0.08, 6.74, 3.2, 0.22)
    disc("seat", "ink", 0, 0, 0.07, 2.59, 0.08)
    disc("rim", "rim", 0, 0, 0.15, 2.43, 0.11)
    disc("flywheel", "wheel", 0, 0, 0.214, 2.26, 0.025)
    disc("axis", "steel", 0, 0, 0.263, 0.47, 0.07)
    disc("hub", "ink", 0, 0, 0.305, 0.27, 0.03)
    for i in range(8):

        def hole(t, i=i):
            return 0.97 * cos(t + i * tau / 8), 0.97 * sin(t + i * tau / 8)

        disc(f"index{i}", "rim", 0, 0, 0.231, 0.098, 0.015, hole)
    for side in (-1, 1):
        for y in (-1.32, 1.32):
            disc(f"bolt{side}-{y}", "steel", side * 3.06, y, 0.05, 0.155, 0.05)
            part(
                f"slot{side}-{y}",
                "box",
                "ink",
                side * 3.06,
                y,
                0.077,
                0.094,
                0.024,
                0.01,
            )
        part(f"guide{side}", "box", "rim", 1.62 * side, 0, 0.215, 0.6, 0.84, 0.37)
        part(
            f"rod{side}", "box", "steel", 1.5 * side, 0, 0.48, 2.46, 0.24, 0.16, slider
        )
        for sign in (-1, 1):
            part(
                f"bearing{side}-{sign}",
                "box",
                "brass",
                1.62 * side,
                0.26 * sign,
                0.51,
                0.54,
                0.25,
                0.22,
            )
        part(f"bridge{side}", "box", "wheel", 1.62 * side, 0, 0.65, 0.54, 0.78, 0.06)
        part(
            f"side{side}",
            "box",
            "orange",
            0.205 * side,
            0,
            0.48,
            0.15,
            1.7,
            0.235,
            slider,
        )
        part(
            f"end{side}",
            "box",
            "orange",
            0,
            0.925 * side,
            0.48,
            0.56,
            0.15,
            0.235,
            slider,
        )
    disc("pin", "brass", 0, 0, 0.425, 0.25, 0.395, pin)
    disc("cap", "ink", 0, 0, 0.633, 0.145, 0.025, pin)
    disc("dot", "white", 0, 0, 0.65, 0.064, 0.015, pin)
    scene = dict(
        schema_version=2,
        id="bench",
        name="Bàn máy",
        materials=materials,
        objects=pieces,
        studio=studio("studio"),
    )
    clip = dict(
        schema_version=2,
        id="turn",
        name="Một vòng",
        scene_id="bench",
        duration_frames=count,
        tracks=tracks,
    )
    camera = dict(position=[0, -3.65, 9.75], target=[0, 0, 0.21], lens_mm=47)
    settings = dict(camera=camera, background=[0.08, 0.12, 0.2])
    episode = dict(
        schema_version=1,
        id="yoke",
        name="Cơ cấu tay quay và con trượt",
        timeline=dict(
            schema_version=1, shots=[dict(clip="turn", count=count, movie=settings)]
        ),
    )
    return scene, clip, episode


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("demo", choices=["dialogue", "yoke"])
    parser.add_argument(
        "--install", action="store_true", help="Install the example sound profiles once"
    )
    parser.add_argument(
        "--fast",
        action="store_true",
        help="Use FXAA without cavity for quick Workbench previews",
    )
    args = parser.parse_args()
    name = args.demo
    content = []
    if name == "yoke":
        scene, clip, episode = mechanism()
        content = [("scene", scene), ("animation", clip)]
    else:
        plan = subprocess.check_output(
            [
                sys.executable,
                "examples/voices.py",
                *(["--install"] if args.install else []),
            ],
            text=True,
        )
        episode = json.loads(plan)
        episode.update(id=name, name="Chuyền bóng")
        for cue in episode["timeline"]["audio"]:
            if "speech" in cue:
                cue["speech"]["smooth_levels"] = True
        for i, actor in enumerate(("ada", "rio")):
            character = load(
                Path("examples/wave-actor.json" if not i else "examples/rio.json")
            )
            scene = load(Path(f"examples/park-{actor}.json"))
            scene["studio"] = studio("paint")
            clip = load(Path(f"examples/lift-{actor}.json"))
            track = clip["poses"][0]
            track.update(curve="continuous", face_curve="continuous")
            for key in track["keys"]:
                t = (key["frame"] - 1) / (clip["duration_frames"] - 1)
                key["smile"] = 0.24 + 0.56 * sin(t * tau * 0.42)
            movie = episode["timeline"]["shots"][i]["movie"]
            movie["camera_keys"][0]["transition"] = "smoother"
            content.extend(
                [("character", character), ("scene", scene), ("animation", clip)]
            )
    project = cli("project", "create", name)
    for rev, (kind, data) in enumerate(content, 1):
        if args.fast and kind == "scene":
            data["studio"]["performance"] = "fast"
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
    cli("episode", "add", name, data=episode)
    print(json.dumps(cli("queue", "add", episode["id"])))


if __name__ == "__main__":
    main()

"""Produce standalone KAE story drafts to compare solid-based characters."""
import argparse
import json
from pathlib import Path
from typing import Any


def make_story(kit: dict[str, Any], ids: list[str], gap: float, dark: bool) -> dict[str, Any]:
    assets = {key: kit["assets"][key] for key in ids}
    extent = 0.0
    top = 0.0
    for key, asset in assets.items():
        for part in asset["parts"]:
            if part["kind"] != "solid":
                raise ValueError(f"{key} requires a custom lineup")
            transform = part.get("transform", {})
            x, _, z = transform.get("position", [0, 0, 0])
            radius = max(transform.get("scale", [1, 1, 1])) / 2
            extent = max(extent, abs(x) + radius)
            top = max(top, z + radius)
    spacing = 2 * extent + gap
    distance = max(spacing * len(ids), top * 16 / 9) * 1.62
    objects = {
        key: {"asset": key, "position": [(i - (len(ids)-1)/2)*spacing, 0, 0], "size": 1, "plays": []}
        for i, key in enumerate(ids)
    }
    materials = [{**m, "color": [0.003]*3, "metallic": 0} if dark else m for m in kit["materials"]]
    return {
        "id": "outline" if dark else "lineup", "schema_version": 1,
        "materials": materials, "assets": assets, "actions": kit["actions"],
        "shots": [{"id": "group", "frames": 2, "objects": objects,
                   "movie": {"camera": {"position": [0, -distance, top/2],
                                        "target": [0, 0, top/2], "lens_mm": 50},
                             "background": [0.95, 0.96, 0.98]}}],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kit", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("assets", nargs="+")
    parser.add_argument("--gap", type=float, default=0.15)
    args = parser.parse_args()
    kit = json.loads(args.kit.read_text(encoding="utf-8"))
    if args.gap < 0 or len(set(args.assets)) != len(args.assets):
        parser.error("Use a nonnegative gap and unique asset IDs")
    if missing := set(args.assets) - set(kit["assets"]):
        parser.error(f"Unknown assets: {sorted(missing)}")
    stories = [make_story(kit, args.assets, args.gap, dark) for dark in (False, True)]
    args.out.mkdir(parents=True, exist_ok=False)
    for story in stories:
        path = args.out / (story["id"] + ".json")
        path.write_text(json.dumps(story, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()

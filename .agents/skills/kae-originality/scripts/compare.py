"""Compare surface similarities in local KAE script JSON drafts."""

from __future__ import annotations

import argparse
import json
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Any


def normalize(text: str) -> str:
    """Ignore case, punctuation and whitespace while preserving accents."""
    folded = unicodedata.normalize("NFC", text).casefold()
    plain = "".join(
        " " if unicodedata.category(char).startswith("P") else char for char in folded
    )
    return " ".join(plain.split())


def read_script(path: Path) -> tuple[dict[str, Any], Counter[str]]:
    try:
        draft = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(draft, dict) or not isinstance(draft.get("shots"), list):
            raise ValueError("expected an object with a shots array")
        shots = []
        lines: Counter[str] = Counter()
        for index, shot in enumerate(draft["shots"], 1):
            if not isinstance(shot, dict):
                raise ValueError(f"shot {index} must be an object")
            frames = shot.get("frames")
            if type(frames) is not int or frames <= 0:
                raise ValueError(f"shot {index} needs a positive integer frames")
            dialogue = shot.get("dialogue", [])
            if not isinstance(dialogue, list):
                raise ValueError(f"shot {index} dialogue must be an array")
            actors: set[str] = set()
            line_count = 0
            for line_index, line in enumerate(dialogue, 1):
                if not isinstance(line, dict) or not isinstance(line.get("text"), str):
                    raise ValueError(f"shot {index} dialogue {line_index} needs text")
                actor = line.get("actor")
                if actor is not None and not isinstance(actor, str):
                    raise ValueError(
                        f"shot {index} dialogue {line_index} actor must be text"
                    )
                if actor:
                    actors.add(actor)
                normalized = normalize(line["text"])
                if normalized:
                    lines[normalized] += 1
                    line_count += 1
            shots.append(
                {
                    "id": shot.get("id"),
                    "frames": frames,
                    "actors": sorted(actors),
                    "dialogue_count": line_count,
                }
            )
        return {
            "file": str(path),
            "dialogue_count": sum(lines.values()),
            "shots": shots,
        }, lines
    except (OSError, ValueError) as exc:
        raise ValueError(f"{path}: {exc}") from exc


def shot_structure(summary: dict[str, Any]) -> list[tuple[int, list[str]]]:
    return [(shot["frames"], shot["actors"]) for shot in summary["shots"]]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("current", type=Path)
    parser.add_argument("others", nargs="+", type=Path)
    args = parser.parse_args()

    try:
        current, current_lines = read_script(args.current)
        comparisons = []
        for path in args.others:
            other, other_lines = read_script(path)
            shared = current_lines & other_lines
            comparisons.append(
                {
                    "other": other,
                    "shared_line_occurrences": sum(shared.values()),
                    "shared_lines": [
                        {"text": line, "count": count}
                        for line, count in sorted(shared.items())
                    ],
                    "same_ordered_shot_structure": shot_structure(current)
                    == shot_structure(other),
                }
            )
    except ValueError as exc:
        parser.error(str(exc))

    print(
        json.dumps(
            {"current": current, "comparisons": comparisons},
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()

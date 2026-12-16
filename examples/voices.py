"""Prepare a two-speaker episode with reusable presets via the public CLI."""

import argparse
import json
from pathlib import Path
import subprocess
import sys


def cli(*args: str, data: dict | None = None) -> dict:
    result = subprocess.run(
        ["kae", *args, "--json"],
        input=json.dumps(data) if data else "",
        stdout=subprocess.PIPE,
        text=True,
    )
    answer = json.loads(result.stdout)
    if result.returncode or not answer["ok"]:
        raise SystemExit(answer.get("error", answer))
    return answer["data"]


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--install",
        action="store_true",
        help="Register the example presets once in a fresh workspace",
    )
    parser.add_argument(
        "--audition",
        action="store_true",
        help="Compare the first line with all ten presets",
    )
    parser.add_argument("--ada", type=Path, default=Path("examples/ada-line.json"))
    parser.add_argument("--rio", type=Path, default=Path("examples/rio-line.json"))
    args = parser.parse_args()
    profiles = load(Path("examples/profiles.json"))
    if args.install:
        for kind, items in profiles.items():
            for item in items:
                cli("library", "add", kind, data=item)
    if args.audition:
        first = load(args.ada)
        samples = [
            dict(
                id=item["id"],
                name=item["name"],
                file=cli(
                    "audio", "preview", "voice", "--asset", item["id"], data=first
                )["file"],
            )
            for item in profiles["voice"]
        ]
        print(json.dumps(samples, ensure_ascii=False, indent=2))
        return
    plan = load(Path("examples/duet.json"))
    plan.update(id="rally", name="Đến lượt tớ!")
    cues = plan["timeline"]["audio"]
    bell = cues[1]
    cues[1] = cli(
        "audio",
        "preview",
        "sound",
        "--asset",
        "chime",
        data={"schema_version": 1, **bell},
    )["cue"]
    for index, (path, actor, profile, last) in enumerate(
        [(args.ada, "ada", "spark", 42), (args.rio, "rio", "warm", 72)], 2
    ):
        request = load(path)
        if request["speech"]["actor"] != actor:
            sys.exit(f"Expected speaker {actor}")
        checked = cli("audio", "intake", data=request)
        request["sha256"] = checked["sha256"]
        cue = cli("audio", "preview", "voice", "--asset", profile, data=request)["cue"]
        if cue["speech"]["end_frame"] > last or cue["start_frame"] < (
            1 if actor == "ada" else 43
        ):
            sys.exit(f"Adjust the take or shot length for {actor}")
        cues[index] = cue
    print(json.dumps(plan, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

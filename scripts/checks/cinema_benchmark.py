"""Compare Studio and Cinema on identical input, in an isolated workspace."""

import argparse
import hashlib
import json
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter
import subprocess
import sys
import resource


def compare(source: Path, width: int, repeats: int, frames: int) -> dict:
    story = json.loads(source.read_text())
    # Isolate visual work and avoid references to the production workspace.
    story.pop("soundtrack", None)
    if len(story["shots"]) != 1 or not story["shots"][0].get("studio"):
        raise ValueError("Supply one studio shot")
    shot = story["shots"][0]
    results = []
    for index in range(repeats):
        for cinema in (bool(index % 2), not bool(index % 2)):
            with TemporaryDirectory() as tmp:

                def cli(*args: str, content: bytes = b"") -> dict:
                    p = subprocess.run(
                        [sys.executable, "-m", "kae", *args, "--json"],
                        cwd=tmp,
                        input=content,
                        capture_output=True,
                    )
                    if p.returncode:
                        raise RuntimeError(p.stdout.decode() or p.stderr.decode())
                    return json.loads(p.stdout)["data"]

                cli("workspace", "init")
                shot["cinema"] = cinema
                start = perf_counter()
                report = cli(
                    "story",
                    "preview",
                    "--clip",
                    shot["id"],
                    "--limit",
                    str(frames),
                    "--width",
                    str(width),
                    content=json.dumps(story).encode(),
                )
                elapsed = perf_counter() - start
                results.append(
                    dict(
                        cinema=cinema,
                        seconds=elapsed,
                        renderer=report["renderer"],
                        frames=report["frames"],
                        sha256=hashlib.sha256(
                            (Path(tmp) / report["path"]).read_bytes()
                        ).hexdigest(),
                    )
                )
    summaries = {}
    for mode in (False, True):
        group = [r for r in results if r["cinema"] == mode]
        summaries["cinema" if mode else "studio"] = dict(
            median_seconds=median(r["seconds"] for r in group),
            identical=len({r["sha256"] for r in group}) == 1,
        )
    return dict(
        width=width,
        runs=results,
        summary=summaries,
        peak_child_rss_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("story", type=Path)
    parser.add_argument("--width", type=int, choices=(640, 1280, 1920), default=1280)
    parser.add_argument("--repeat", type=int, choices=range(2, 11), default=3)
    parser.add_argument(
        "--frames", type=int, choices=range(1, 481), default=72, metavar="1..480"
    )
    args = parser.parse_args()
    data = compare(args.story, args.width, args.repeat, args.frames)
    print(json.dumps(data, indent=2))
    sys.exit(int(not all(row["identical"] for row in data["summary"].values())))

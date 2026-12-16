"""Run three fixed KAE previews through the installed CLI, in new workspaces."""

import argparse
import hashlib
import json
import resource
from pathlib import Path
from statistics import median
from subprocess import run
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

ROOT = Path(__file__).resolve().parents[2]


def command(work: Path, *args: str, source: bytes = b"") -> dict:
    result = run(
        [sys.executable, "-m", "kae", *args, "--json"],
        cwd=work,
        input=source,
        capture_output=True,
    )
    if result.returncode:
        raise RuntimeError(result.stdout.decode() or result.stderr.decode())
    return json.loads(result.stdout)["data"]


def measure(work: Path, scene: str, width: int, repeats: int) -> dict:
    command(work, "workspace", "init")

    def read(name: str) -> bytes:
        return (ROOT / "examples" / (name + ".json")).read_bytes()

    if scene == "studio":
        command(work, "library", "add", "kit", source=read("workshop"))
        kit = command(
            work, "character", "create", "--asset", "workshop", source=read("cast")
        )
        command(work, "library", "add", "kit", source=(work / kit["path"]).read_bytes())
        plan = command(work, "story", "plan", "--asset", "grove", source=read("studio"))
        data = json.loads((work / plan["path"]).read_bytes())
    else:
        data = json.loads(read(scene))
    clip = data["shots"][0]["id"]
    timings = []
    digests = []
    for i in range(repeats):
        source = json.dumps(data | {"id": f"benchmark-{i}"}).encode()
        flags = ["--clip", clip, "--width", str(width)]
        start = perf_counter()
        preview = command(work, "story", "preview", *flags, source=source)
        timings.append(perf_counter() - start)
        digests.append(
            hashlib.sha256((work / preview["path"]).read_bytes()).hexdigest()
        )
    review = command(work, "story", "review", *flags, source=source)
    return dict(
        scene=scene,
        width=width,
        frames=preview["frames"],
        renderer=preview["renderer"],
        seconds=timings,
        median_seconds=median(timings),
        fps=preview["frames"] / median(timings),
        identical=len(set(digests)) == 1,
        video_sha256=digests,
        passed=review["passed"],
        issues=review["issues"],
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--width", type=int, choices=(640, 1280, 1920), default=1280)
    parser.add_argument("--repeat", type=int, choices=range(1, 11), default=3)
    args = parser.parse_args()
    scenes = []
    for scene in ("contact", "studio-impact", "studio"):
        with TemporaryDirectory() as tmp:
            scenes.append(measure(Path(tmp), scene, args.width, args.repeat))
    print(
        json.dumps(
            dict(
                scenes=scenes,
                peak_child_rss_kib=resource.getrusage(
                    resource.RUSAGE_CHILDREN
                ).ru_maxrss,
            ),
            indent=2,
        )
    )
    return int(any(not item["passed"] or not item["identical"] for item in scenes))


if __name__ == "__main__":
    raise SystemExit(main())

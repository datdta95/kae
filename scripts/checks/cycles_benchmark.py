"""Benchmark an identical Cycles frame through the public CLI in a fresh workspace."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import time
from statistics import median


def invoke(*args: str, data: dict | None = None) -> dict:
    proc = subprocess.run(
        ["kae", *args, "--json"],
        input=json.dumps(data) if data else "",
        text=True,
        capture_output=True,
    )
    response = json.loads(proc.stdout)
    if proc.returncode or not response["ok"]:
        raise RuntimeError(response.get("error", response)["message"])
    return response["data"]


def benchmark(samples: int, repeats: int) -> dict:
    source = Path(__file__).resolve().parent
    if not (source / "preview.json").is_file():
        source = source.parents[1] / "examples"

    def load(name: str) -> dict:
        return json.loads((source / f"{name}.json").read_text())

    invoke("workspace", "init")
    project = invoke("project", "create", "bench")
    for rev, (kind, name) in enumerate(
        [("character", "performer"), ("scene", "stage"), ("animation", "motion")], 1
    ):
        invoke(
            "project",
            "add-" + kind,
            "bench",
            "--id",
            project["project_id"],
            "--revision",
            str(rev),
            data=load(name),
        )
    invoke("project", "validate", "bench")
    config = load("preview") | dict(resolution=[1280, 720], samples=samples)
    results = []
    for device in ("cpu", "cuda", "auto"):
        for _ in range(repeats):
            start = time.monotonic()
            try:
                result = invoke(
                    "project",
                    "preview",
                    "bench",
                    "--clip",
                    "hosted_greeting",
                    "--frame",
                    "19",
                    data=config | dict(device=device),
                )
            except RuntimeError as exc:
                if device != "cuda":
                    raise
                results.append(
                    dict(requested=device, status="failed", error=str(exc)[-900:])
                )
                break
            elapsed = time.monotonic() - start
            receipt = result["device"]
            if receipt["requested"] != device or (
                device != "auto" and device != receipt["selected"]
            ):
                raise RuntimeError("Unexpected render device")
            frame = Path(result["path"]) / "frame-0019.png"
            pixels = subprocess.check_output(
                [
                    "ffmpeg",
                    "-loglevel",
                    "error",
                    "-i",
                    str(frame),
                    "-pix_fmt",
                    "rgb24",
                    "-f",
                    "rawvideo",
                    "-",
                ]
            )
            if len(pixels) != 1280 * 720 * 3:
                raise RuntimeError("Unexpected decoded image size")
            results.append(
                dict(
                    **receipt,
                    status="complete",
                    seconds=round(elapsed, 3),
                    rgb_sha256=hashlib.sha256(pixels).hexdigest(),
                )
            )
    times = {
        device: [
            r["seconds"]
            for r in results
            if r["status"] == "complete" and r["requested"] == device
        ]
        for device in ("cpu", "cuda")
    }
    speedup = (
        round(median(times["cpu"]) / median(times["cuda"]), 3)
        if len(times["cuda"]) == repeats and all(times["cuda"])
        else None
    )
    return dict(
        blender=subprocess.check_output(
            ["blender", "--version"], text=True
        ).splitlines()[0],
        clip="hosted_greeting",
        frame=19,
        config=config,
        results=results,
        cuda_speedup=speedup,
    )


def main() -> None:
    import os

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samples", type=int, default=8, choices=range(1, 65))
    parser.add_argument("--repeats", type=int, default=1, choices=range(1, 11))
    args = parser.parse_args()
    previous = Path.cwd()
    with TemporaryDirectory() as work:
        try:
            os.chdir(work)
            result = benchmark(args.samples, args.repeats)
        finally:
            os.chdir(previous)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()

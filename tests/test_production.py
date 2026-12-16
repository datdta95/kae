"""Production queue tests use a simulated worker, no video or GPU required."""

import fcntl
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil

import pytest

from kae import production as prod
from kae.animation.pose import PoseTrack
from kae.backends.blender import RenderError
from kae.cli import execute, parse, Usage
from kae.core.project import Conflict

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def read(name):
    return json.loads((EXAMPLES / (name + ".json")).read_text())


def test_continuous_passes_through_middle_key():
    def pose(curve):
        track = PoseTrack(
            object_id="ada",
            curve=curve,
            keys=[
                dict(frame=f, joints={"head": [0, 0, x]})
                for f, x in [(1, 0), (11, 30), (26, 75), (41, -30)]
            ],
        )
        return [track.sample(i)["joints"]["head"][2] for i in range(1, 42)]

    curve = pose("continuous")
    assert curve[::10][:2] == [0, 30]
    assert curve[11] - curve[9] > 5
    assert pose("smooth")[11] - pose("smooth")[9] < 2
    assert min(curve) == -30 and max(curve) == 75
    assert curve[25] == 75


@pytest.fixture
def cli(tmp_path, monkeypatch):
    def run(*args, data=None):
        monkeypatch.setattr("kae.cli.read_object", lambda: data)
        return execute(parse(list(args)), tmp_path)

    run("workspace", "init")
    p = run("project", "create", "show")
    for rev, (kind, file) in enumerate(
        [("character", "wave-actor"), ("scene", "steps"), ("animation", "follow-ball")],
        1,
    ):
        run(
            "project",
            "add-" + kind,
            "show",
            "--id",
            p["project_id"],
            "--revision",
            str(rev),
            data=read(file),
        )
    plan = read("bounce")
    (tmp_path / "examples").mkdir()
    for cue in plan["timeline"]["audio"]:
        shutil.copy(EXAMPLES.parent / cue["file"], tmp_path / cue["file"])
    return run


def test_freeze_and_fifo(cli, tmp_path):
    episode = read("bounce")
    meta = cli("episode", "add", "show", data=episode)
    assert meta["frames"] == 72 and meta["revision"] == 4
    with pytest.raises(Conflict):
        cli("episode", "add", "show", data=episode)
    assert cli("episode", "list")["entries"][0]["name"] == episode["name"]
    assert cli("episode", "info", "bounce-01")["sha256"] == meta["sha256"]
    assert cli("queue", "run") == {"status": "idle"}
    with pytest.raises(FileNotFoundError):
        cli("queue", "add", "absent")
    for i in (1, 2):
        assert cli("queue", "add", "bounce-01")["id"] == i
    assert len(cli("queue", "list")["entries"]) == 2
    with (tmp_path / "outputs/.render.lock").open("a") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        with pytest.raises(Conflict):
            cli("queue", "run")
    assert cli("queue", "info", "1")["attempts"] == 0


@pytest.mark.parametrize(
    "invalid",
    [
        ("queue", "run", "--limit", "0"),
        ("queue", "list", "bad"),
        ("episode", "add"),
        ("queue", "info"),
        ("episode", "list", "--limit", "3"),
    ],
)
def test_queue_usage(invalid, tmp_path):
    with pytest.raises(Usage):
        execute(parse(list(invalid)), tmp_path)


def test_restart(cli, tmp_path, monkeypatch):
    episode = read("bounce")
    cli("episode", "add", "show", data=episode)
    cli("queue", "add", "bounce-01")
    (tmp_path / "projects").rename(tmp_path / "removed")
    (tmp_path / "examples").rename(tmp_path / "sources")
    calls = []

    def render(stage, folder, packet, **options):
        for f in packet["frames"]:
            i = f["number"]
            if i in packet["skip"]:
                continue
            calls.append(i)
            path = stage / f"frame-{i:04d}.png"
            path.write_bytes(bytes([i]))
            path.with_suffix(".sha256").write_text(
                sha256(path.read_bytes()).hexdigest()
            )
            if len(calls) == 3:
                raise KeyboardInterrupt
            if len(calls) == 6:
                raise RenderError("simulated crash")

    def finish(folder, stage, count, wav):
        assert count == 72 and wav[:4] == b"RIFF"
        (folder / "movie.mp4").write_bytes(b"film")

    monkeypatch.setattr(prod, "_render_shot", render)
    monkeypatch.setattr(prod, "verify_png", lambda *args: None)
    monkeypatch.setattr(prod, "finish", finish)
    result = cli("queue", "run")
    assert result["status"] == "paused" and result["completed"] == 3
    (tmp_path / "outputs/jobs/1/frames/frame-0002.png").write_bytes(b"damage")
    assert cli("queue", "run", "1", "--limit", "2")["completed"] == 4
    assert calls == [1, 2, 3, 2, 4]
    with pytest.raises(RenderError, match="simulated"):
        cli("queue", "run", "1")
    assert cli("queue", "info", "1")["status"] == "failed"
    assert cli("queue", "run") == {"status": "idle"}
    done = cli("queue", "run", "1")
    assert done["status"] == "complete" and done["attempts"] == 4
    assert calls[4:] == list(range(4, 73))
    assert (tmp_path / done["path"]).read_bytes() == b"film"
    assert cli("queue", "run", "1") == done
    (tmp_path / done["path"]).unlink()
    assert cli("queue", "run", "1")["attempts"] == 5
    assert len(calls) == 73


def test_snapshot_mismatch(cli, tmp_path):
    cli("episode", "add", "show", data=read("bounce"))
    cli("queue", "add", "bounce-01")
    folder = tmp_path / "outputs/jobs/1/frames"
    folder.mkdir(parents=True)
    (folder / "frame-0001.png").write_bytes(b"old")
    with pytest.raises(RenderError, match="another snapshot"):
        cli("queue", "run")


def test_empty_catalog_read_only(tmp_path):
    for command in ("episode", "queue"):
        assert execute(parse([command, "list"]), tmp_path) == {"entries": []}
        with pytest.raises(FileNotFoundError):
            execute(parse([command, "info", "1"]), tmp_path)
    assert not (tmp_path / "outputs").exists()


def test_interrupted_marker_recovered_only_without_frames(cli, tmp_path, monkeypatch):
    meta = cli("episode", "add", "show", data=read("bounce"))
    cli("queue", "add", "bounce-01")
    folder = tmp_path / "outputs/jobs/1"
    (folder / "frames").mkdir(parents=True)
    marker = folder / "episode.sha256"
    marker.write_bytes(b"")

    def stop(*args, **kwargs):
        raise KeyboardInterrupt

    monkeypatch.setattr(prod, "_render_shot", stop)
    assert cli("queue", "run")["status"] == "paused"
    assert marker.read_text() == meta["sha256"]


def test_pack_after_removing_sources(cli, tmp_path, monkeypatch):
    from zipfile import ZipFile

    frozen = cli("episode", "add", "show", data=read("bounce"))
    shutil.rmtree(tmp_path / "projects")
    shutil.rmtree(tmp_path / "examples")
    exported = cli("episode", "pack", "bounce-01")
    target = tmp_path / "new"
    with ZipFile(tmp_path / exported["path"]) as archive:
        archive.extractall(target)
        assert "outputs/queue.sqlite3" not in archive.namelist()
    data = json.loads((target / "episode.json").read_text())
    for cue in data["timeline"]["audio"]:
        assert sha256((target / cue["file"]).read_bytes()).hexdigest() == cue["sha256"]
    monkeypatch.setattr("kae.cli.read_object", lambda: data)
    assert (
        execute(parse(["episode", "add", "show"]), target)["sha256"] == frozen["sha256"]
    )


def test_cache_report_prune_and_film(cli, tmp_path, monkeypatch):
    from kae import delivery

    cli("episode", "add", "show", data=read("bounce"))
    cli("queue", "add", "bounce-01")
    assert cli("queue", "run", "1", "--cache-mib", "1")["status"] == "paused"
    with pytest.raises(Conflict):
        cli("queue", "prune", "1")
    folder = tmp_path / "outputs/jobs/1"
    frame = folder / "frames/frame-0001.png"
    frame.write_bytes(b"png")
    frame.with_suffix(".sha256").write_text(sha256(b"png").hexdigest())
    extra = frame.parent / "keep.txt"
    extra.write_text("keep")
    movie = folder / "movie.mp4"
    movie.write_bytes(b"ok")
    with prod.connect(tmp_path) as db:
        db.execute(
            "UPDATE jobs SET status='complete',completed=72,path='outputs/jobs/1/movie.mp4',digest=?",
            (sha256(b"ok").hexdigest(),),
        )
    assert cli("queue", "cache", "1")["frames"] == 1
    report = cli("queue", "report", "1")
    assert json.loads((tmp_path / report["path"]).read_text())["verified"]

    def concat(paths, out):
        assert (
            paths[0] == paths[1]
            and paths[0] != movie
            and paths[0].read_bytes() == b"ok"
        )
        out.write_bytes(b"okok")
        return {"frames": 144}

    monkeypatch.setattr(delivery, "concatenate", concat)
    film = dict(schema_version=1, id="pair", jobs=[1, 1])
    assert cli("film", "build", data=film)["frames"] == 144
    with pytest.raises(Conflict):
        cli("film", "build", data=film)
    movie.write_bytes(b"changed")
    with pytest.raises(Conflict):
        cli("queue", "prune", "1")
    assert frame.exists()
    movie.write_bytes(b"ok")
    monkeypatch.setattr(prod, "verify_png", lambda *args: None)
    assert cli("queue", "prune", "1")["frames"] == 1
    assert not frame.exists() and extra.exists() and movie.exists()
    assert cli("queue", "info", "1")["events"][-1]["status"] == "pruned"


def test_phonemes_tied_events_and_keys():
    from kae.render.timeline import Speech, Timeline, lips

    speech = Speech(
        actor="ada",
        start_frame=2,
        end_frame=4,
        text="hello",
        language="en",
        phonemes=[
            dict(ms=0, phone="m"),
            dict(ms=42, phone="a"),
            dict(ms=42, phone="O"),
        ],
        keys=[dict(frame=4, shape="closed")],
    )
    poses = [{} for _ in range(4)]
    lips([{"poses": {"ada": p}} for p in poses], speech, [1.0] * 4, 2)
    assert not poses[0] and poses[1]["mouth_open"] == 0
    assert poses[2]["mouth_round"] == 1 and poses[3]["mouth_open"] == 0
    plan = read("duet")["timeline"]
    next(c for c in plan["audio"] if "speech" in c)["speech"]["phonemes"].reverse()
    with pytest.raises(ValueError, match="nondecreasing"):
        Timeline.model_validate(plan)


def test_archive_validates_clip_before_capture(cli):
    from kae.core.validation import Invalid

    plan = read("bounce")
    plan["timeline"]["shots"][0]["clip"] = "missing"
    with pytest.raises(Invalid, match="Unknown clip"):
        cli("episode", "add", "show", data=plan)
    assert cli("episode", "list")["entries"] == []


def test_reuse_tracks_dependencies_and_quality():
    from kae.frame_cache import visual_keys
    from copy import deepcopy

    shots = [
        {
            "settings": {"studio": {"shadow": 0.4}},
            "frames": [{"number": 1}, {"number": 2}, {"number": 3}],
        },
        {"settings": {}, "frames": [{"number": 4}]},
    ]
    original = visual_keys(shots)
    changed = deepcopy(shots)
    changed[0]["frames"][1]["poses"] = {"ada": {"smile": 0.8}}
    edited = visual_keys(changed)
    assert [n for n in original if original[n] != edited[n]] == [2, 3]
    shots[0]["settings"]["studio"]["performance"] = "fast"
    assert visual_keys(shots)[1] != original[1]


def test_incremental_job_reuse(cli, tmp_path, monkeypatch):
    data = read("bounce")
    data["timeline"]["audio"] = []
    cli("episode", "add", "show", data=data)
    calls = []

    def render(stage, folder, packet, **options):
        for f in packet["frames"]:
            n = f["number"]
            if n not in packet["skip"]:
                calls.append(n)
                path = stage / f"frame-{n:04d}.png"
                path.write_bytes(bytes([n]))
                path.with_suffix(".sha256").write_text(
                    sha256(path.read_bytes()).hexdigest()
                )

    def finish(folder, *args):
        (folder / "movie.mp4").write_bytes(b"film")

    monkeypatch.setattr(prod, "_render_shot", render)
    monkeypatch.setattr(prod, "verify_png", lambda *args: None)
    monkeypatch.setattr(prod, "finish", finish)
    for _ in range(4):
        cli("queue", "add", "bounce-01")
    with pytest.raises(Conflict):
        cli("queue", "run", "2", "--reuse-from", "1")
    with pytest.raises(Conflict):
        cli("queue", "run", "1", "--reuse-from", "1")
    with pytest.raises(FileNotFoundError):
        cli("queue", "run", "1", "--reuse-from", "99")
    cli("queue", "run", "1")
    assert calls == list(range(1, 73))
    calls.clear()
    frames = tmp_path / "outputs/jobs/1/frames"
    bad = frames / "frame-0002.png"
    bad.write_bytes(b"modified")
    bad.with_suffix(".sha256").write_text(sha256(b"modified").hexdigest())
    (frames / "frame-0004.png").unlink()
    paused = cli("queue", "run", "2", "--reuse-from", "1", "--limit", "3")
    assert paused["status"] == "paused" and paused["completed"] == 3
    assert paused["reuse"] == [dict(attempt=1, source=1, frames=2)]
    done = cli("queue", "run", "2", "--reuse-from", "1")
    assert done["status"] == "complete" and done["reuse"][-1]["frames"] == 68
    assert calls == [2, 4]
    assert not (frames / "frame-0001.png").samefile(
        tmp_path / "outputs/jobs/2/frames/frame-0001.png"
    )
    cli("queue", "prune", "2")
    calls.clear()
    assert cli("queue", "run", "3", "--reuse-from", "2")["reuse"][0]["frames"] == 0
    assert calls == list(range(1, 73))
    (frames / "frame-0004.png").symlink_to(bad)
    with pytest.raises(RenderError, match="link"):
        cli("queue", "run", "4", "--reuse-from", "1")
    failed = cli("queue", "info", "4")
    assert failed["status"] == "failed" and failed["completed"] == 2
    assert failed["reuse"] == [dict(attempt=1, source=1, frames=2)]
    (frames / "frame-0004.png").unlink()
    calls.clear()
    resumed = cli("queue", "run", "4", "--reuse-from", "1")
    assert calls == [2, 4]
    assert resumed["reuse"] == failed["reuse"] + [dict(attempt=2, source=1, frames=68)]


@pytest.mark.parametrize(
    "args",
    [("queue", "run", "--reuse-from", "0"), ("episode", "list", "--reuse-from", "1")],
)
def test_reuse_flag_usage(cli, args):
    with pytest.raises(Usage):
        cli(*args)


def cycles_episode(mode, *, name="cuda-test", mixed=False):
    episode = read("bounce")
    episode.update(id=name)
    timeline = episode["timeline"]
    timeline["audio"] = []
    shot = timeline["shots"][0]
    shot.update(count=3, interactions=[])
    shot["movie"]["cycles"] = {
        "device": mode,
        "samples": 1,
        "lights": read("preview")["lights"],
    }
    if mixed:
        timeline["shots"].insert(
            0,
            shot | {"movie": {k: v for k, v in shot["movie"].items() if k != "cycles"}},
        )
    return episode


def simulated_cycles(monkeypatch, *, signature=None, fail_at=None):
    from kae.backends import blender, video

    calls = []

    def render(stage, folder, packet, **options):
        selected = None
        if "device" in packet:
            mode = packet["device"]
            selected = "cpu" if mode == "cpu" or packet.get("cpu_retry") else "cuda"
            proof = dict(
                requested=mode,
                selected=selected,
                devices=["Test GPU"] if selected == "cuda" else [],
                reason=packet.get("cpu_retry"),
            )
            filename = "device.json"
            if shot := packet.get("queue_shot"):
                proof["signature"] = [
                    "sim-build",
                    *([signature[0]] if selected == "cuda" else []),
                ]
                if pinned := packet.get("pinned_device"):
                    if proof["signature"] != pinned["signature"]:
                        raise RenderError("Cycles device or Blender build changed")
                    proof = pinned
                filename = f"device-{shot:04d}.json"
            (stage / filename).write_text(json.dumps(proof))
        for frame in packet["frames"]:
            n = frame["number"]
            if n in packet.get("skip", []):
                continue
            calls.append((n, selected))
            if fail_at == n and selected == "cuda":
                raise RenderError("simulated CUDA render error")
            path = stage / f"frame-{n:04d}.png"
            path.write_bytes(bytes([n]))
            if packet.get("checkpoint"):
                path.with_suffix(".sha256").write_text(
                    sha256(path.read_bytes()).hexdigest()
                )

    def finish(folder, *args):
        (folder / "movie.mp4").write_bytes(b"film")

    def encode(stage, fps):
        assert sorted(p.read_bytes()[0] for p in stage.glob("*.png")) == list(
            range(1, 7)
        )
        path = stage / "movie.mp4"
        path.write_bytes(b"film")
        return path

    monkeypatch.setattr(prod, "_render_shot", render)
    monkeypatch.setattr(blender, "_render_shot", render)
    monkeypatch.setattr(prod, "verify_png", lambda *args: None)
    monkeypatch.setattr(prod, "finish", finish)
    monkeypatch.setattr(video, "encode", encode)
    return calls


def test_timeline_cycles_retry_preserves_workbench_shot(cli, monkeypatch):
    calls = simulated_cycles(monkeypatch, fail_at=5)
    plan = cycles_episode("auto", mixed=True)["timeline"]
    result = cli("project", "timeline", "show", data=plan)
    assert result["frames"] == 6
    assert calls == [
        (1, None),
        (2, None),
        (3, None),
        (4, "cuda"),
        (5, "cuda"),
        (4, "cpu"),
        (5, "cpu"),
        (6, "cpu"),
    ]
    assert result["devices"][0]["shot"] == 2
    assert result["devices"][0]["device"]["selected"] == "cpu"


def test_cycles_queue_pin_and_cache_identity(cli, monkeypatch, tmp_path):
    signature = ["gpu-a"]
    calls = simulated_cycles(monkeypatch, signature=signature)
    cli("episode", "add", "show", data=cycles_episode("auto"))
    cli("queue", "add", "cuda-test")
    paused = cli("queue", "run", "1", "--limit", "1")
    assert paused["status"] == "paused"
    assert paused["devices"] == [
        {
            "shot": 1,
            "device": dict(
                requested="auto", selected="cuda", devices=["Test GPU"], reason=None
            ),
        }
    ]
    signature[0] = "gpu-b"
    with pytest.raises(RenderError, match="device or Blender build changed"):
        cli("queue", "run", "1")
    assert cli("queue", "info", "1")["completed"] == 1
    assert calls == [(1, "cuda")]
    signature[0] = "gpu-a"
    assert cli("queue", "run", "1")["status"] == "complete"
    for job, device_id, reused in [(2, "gpu-b", 0), (3, "gpu-a", 2)]:
        signature[0] = device_id
        cli("queue", "add", "cuda-test")
        first = cli("queue", "run", str(job), "--limit", "1", "--reuse-from", "1")
        assert first["reuse"][0]["frames"] == 0
        done = cli("queue", "run", str(job), "--reuse-from", "1")
        assert done["reuse"][-1]["frames"] == reused
        assert done["status"] == "complete"
    marker = tmp_path / "outputs/jobs/1/frames/device-0001.json"
    assert json.loads(marker.read_text())["signature"] == ["sim-build", "gpu-a"]


def test_cycles_queue_falls_back_only_before_a_proved_checkpoint(cli, monkeypatch):
    signature = ["same-gpu"]
    simulated_cycles(monkeypatch, signature=signature, fail_at=1)
    cli("episode", "add", "show", data=cycles_episode("auto"))
    cli("queue", "add", "cuda-test")
    done = cli("queue", "run", "1")
    assert done["status"] == "complete"
    assert done["devices"][0]["device"]["requested"] == "auto"
    assert done["devices"][0]["device"]["selected"] == "cpu"
    simulated_cycles(monkeypatch, signature=signature, fail_at=2)
    cli("queue", "add", "cuda-test")
    with pytest.raises(RenderError, match="simulated CUDA render"):
        cli("queue", "run", "2")
    failed = cli("queue", "info", "2")
    assert failed["completed"] == 1
    assert failed["devices"][0]["device"]["selected"] == "cuda"


def test_strict_queue_does_not_claim_unavailable_cuda(cli, monkeypatch):
    calls = []

    def unavailable(stage, folder, packet, **options):
        calls.append(packet["device"])
        raise RenderError("CUDA required: Blender did not enumerate a CUDA device")

    monkeypatch.setattr(prod, "_render_shot", unavailable)
    cli("episode", "add", "show", data=cycles_episode("cuda"))
    cli("queue", "add", "cuda-test")
    with pytest.raises(RenderError, match="CUDA required"):
        cli("queue", "run", "1")
    assert calls == ["cuda"]
    failed = cli("queue", "info", "1")
    assert failed["status"] == "failed" and failed["completed"] == 0
    assert "devices" not in failed


@pytest.mark.skipif(os.getenv("KAE_CUDA_SMOKE") != "1", reason="Needs a CUDA GPU")
def test_real_cuda_mixed_timeline_and_queue(cli, tmp_path):
    episode = cycles_episode("cuda", mixed=True)
    for i, shot in enumerate(episode["timeline"]["shots"]):
        shot["count"] = i + 1
    episode["timeline"]["audio"] = [
        {"file": "examples/bells.wav", "gain": 0.2, "start_frame": 1}
    ]
    direct = cli("project", "timeline", "show", data=episode["timeline"])
    assert direct["devices"][0]["shot"] == 2
    assert direct["devices"][0]["device"]["selected"] == "cuda"
    prod.validate_movie(tmp_path / direct["path"], 3, True)
    cli("episode", "add", "show", data=episode)
    cli("queue", "add", "cuda-test")
    paused = cli("queue", "run", "1", "--limit", "2")
    assert paused["completed"] == 2 and paused["status"] == "paused"
    done = cli("queue", "run", "1")
    assert done["status"] == "complete" and done["completed"] == 3
    assert done["devices"] == paused["devices"] == direct["devices"]
    prod.validate_movie(tmp_path / done["path"], 3, True)
    film = cli(
        "film", "build", data={"schema_version": 1, "id": "cuda-film", "jobs": [1, 1]}
    )
    assert film["source_devices"] == {"1": done["devices"]}
    prod.validate_movie(tmp_path / film["path"], 6, True)

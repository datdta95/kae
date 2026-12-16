"""Portable preview tests. No local Blender installation is required."""

from pathlib import Path
import json
import subprocess

import pytest
from pydantic import ValidationError

from kae.animation import Animation
from kae.backends import blender
from kae.character import Character
from kae.core.project import ProjectManager
from kae.core.validation import Invalid
from kae.core.workspace import initialize_workspace
from kae.render import Preview, packet, sample
from kae.scene import Scene

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def read(name):
    return json.loads((EXAMPLES / f"{name}.json").read_text(encoding="utf-8"))


@pytest.fixture
def content():
    actor = Character.model_validate(read("performer"))
    return (
        Scene.model_validate(read("stage")),
        {actor.id: actor},
        Animation.model_validate(read("motion")),
        Preview.model_validate(read("preview")),
        0,
    )


def test_packet_samples_and_accessories(content):
    full = packet(*content)
    assert len(full["frames"]) == 120
    assert full["frames"][18] == packet(*content, frame=19)["frames"][0]
    assert full["frames"][18]["states"] == {"host": "greeting"}
    assert sample(content[2], 19)["transforms"]["ball"]["position"][2] == 1.42
    host = next(obj for obj in full["objects"] if obj["id"] == "host")
    assert len(host["parts"]) > 12
    assert "NaN" not in json.dumps(full, allow_nan=False)
    assert (
        content[1]["character_ada"].identity_signature()
        != Character.model_validate(read("character")).identity_signature()
    )


def test_accessories_unique():
    data = read("performer")
    data["accessories"][0]["id"] = "head"
    with pytest.raises(ValidationError, match="Duplicate"):
        Character.model_validate(data)


@pytest.mark.parametrize(
    "field,value",
    [("samples", 0), ("resolution", [1920, 1080]), ("lights", []), ("samples", True)],
)
def test_invalid_settings(field, value):
    with pytest.raises(ValidationError):
        Preview.model_validate(read("preview") | {field: value})


def test_invalid_camera():
    data = read("preview")
    data["camera"]["target"] = data["camera"]["position"]
    with pytest.raises(ValidationError, match="Target"):
        Preview.model_validate(data)


def test_bounds(content):
    scene, characters, clip, settings, seed = content
    long_clip = clip.model_copy(update={"duration_frames": 481})
    with pytest.raises(ValueError, match="20 seconds"):
        packet(scene, characters, long_clip, settings, seed)
    assert (
        packet(scene, characters, long_clip, settings, seed, 481)["frames"][0]["number"]
        == 481
    )


@pytest.mark.parametrize("mode", ["error", "missing", "invalid", "truncated"])
def test_incomplete_render_not_published(content, tmp_path, monkeypatch, mode):
    def fake(cmd, **kwargs):
        assert "--disable-autoexec" in cmd
        stage = Path(cmd[-1])
        assert (stage / "packet.json").is_file()
        if mode == "invalid":
            (stage / "frame-0001.png").write_bytes(b"oops")
        if mode == "truncated":
            (stage / "frame-0001.png").write_bytes(
                b"\x89PNG\r\n\x1a\n" + b"x" * 8 + b"\x00\x00\x02\x80\x00\x00\x01h"
            )
        return subprocess.CompletedProcess(cmd, 1 if mode == "error" else 0)

    monkeypatch.setattr(subprocess, "run", fake)
    with pytest.raises(blender.RenderError):
        blender.render(tmp_path, packet(*content, frame=1))
    assert not list((tmp_path / "outputs").glob("preview-*"))


def test_linked_animation_project(tmp_path):
    initialize_workspace(tmp_path)
    manager = ProjectManager(tmp_path)
    p = manager.create("demo")

    def add(kind, rev, data):
        return manager.add_definition("demo", p.project_id, rev, kind, data)

    with pytest.raises(Invalid, match="registered"):
        add("animation", 1, read("motion"))
    assert not list((tmp_path / "projects/demo/assets").iterdir())
    add("character", 1, read("performer"))
    add("scene", 2, read("stage"))
    invalid = read("motion")
    invalid["tracks"][0]["object_id"] = "ghost"
    with pytest.raises(Invalid, match="ghost"):
        add("animation", 3, invalid)
    add("animation", 3, read("motion"))
    stored, scene, characters, clip = manager.animation("demo", "hosted_greeting")
    assert (stored.revision, scene.id, len(characters), clip.duration_frames) == (
        4,
        "hosted",
        1,
        120,
    )
    with pytest.raises(Invalid, match="registered"):
        manager.update("demo", p.project_id, 4, {"scenes": []})
    assert manager.load("demo") == stored


def test_concurrent_render_blocked(content, tmp_path):
    import fcntl

    outputs = tmp_path / "outputs"
    outputs.mkdir()
    with (outputs / ".render.lock").open("w") as locked:
        fcntl.flock(locked, fcntl.LOCK_EX)
        with pytest.raises(blender.RenderError, match="already running"):
            blender.render(tmp_path, packet(*content, frame=1))


def test_cli_animation_without_blender(tmp_path):
    import sys

    def call(*args, stdin=None, code=0):
        completed = subprocess.run(
            [sys.executable, "-m", "kae", *args, "--json"],
            cwd=tmp_path,
            input=json.dumps(stdin),
            text=True,
            capture_output=True,
            timeout=20,
        )
        assert completed.returncode == code, completed
        return json.loads(completed.stdout)["data" if code == 0 else "error"]

    call("workspace", "init")
    info = call("project", "create", "test")
    for rev, (kind, name) in enumerate(
        [("character", "performer"), ("scene", "stage"), ("animation", "motion")], 1
    ):
        info = call(
            "project",
            f"add-{kind}",
            "test",
            "--id",
            info["project_id"],
            "--revision",
            str(rev),
            stdin=read(name),
        )
    assert info["revision"] == 4
    assert call(
        "schema", "validate", "animation", "--schema-version", "2", stdin=read("motion")
    )["valid"]
    assert call("schema", "validate", "preview", stdin=read("preview"))["valid"]
    args = ("test", "--clip", "hosted_greeting", "--frame")
    assert call("project", "sample", *args, "19")["states"] == {"host": "greeting"}
    assert call("project", "sample", *args, "0", code=2)["code"] == "USAGE_ERROR"
    assert (
        call("project", "preview", *args, "19", stdin={"resolution": [10, 10]}, code=2)[
            "code"
        ]
        == "VALIDATION_FAILED"
    )
    assert not (tmp_path / "outputs").exists()


def test_png_integrity(tmp_path):
    import struct
    import zlib

    def chunk(tag, data):
        return (
            struct.pack(">I", len(data))
            + tag
            + data
            + struct.pack(">I", zlib.crc32(tag + data))
        )

    path = tmp_path / "frame.png"
    prefix = b"\x89PNG\r\n\x1a\n" + chunk(
        b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    )
    end = chunk(b"IEND", b"")
    pixels = chunk(b"IDAT", zlib.compress(b"\0\xff\x00\x00"))
    path.write_bytes(prefix + pixels + end)
    blender.verify_png(path, [1, 1])
    for body in (
        b"",
        pixels[:-1] + bytes([pixels[-1] ^ 1]),
        chunk(b"IDAT", b"invalid"),
        chunk(b"IDAT", zlib.compress(b"\0")),
    ):
        path.write_bytes(prefix + body + end)
        with pytest.raises(blender.RenderError):
            blender.verify_png(path, [1, 1])


def test_device_is_a_render_request(content):
    scene, actors, clip, settings, seed = content
    assert packet(*content, frame=1)["device"] == "cpu"
    for device in ("auto", "cuda"):
        opts = Preview.model_validate(settings.model_dump() | {"device": device})
        assert packet(scene, actors, clip, opts, seed, 1)["device"] == device
    with pytest.raises(ValidationError):
        Preview.model_validate(settings.model_dump() | {"device": "gpu"})


def test_retry_isolated_from_failed_gpu(tmp_path, monkeypatch, content):
    calls = []

    def attempt(stage, temp, shot):
        mode = shot["device"]
        calls.append(mode)
        metadata = dict(
            requested=mode,
            selected="cuda" if mode == "auto" else "cpu",
            devices=["test"] if mode == "auto" else [],
            reason=None,
        )
        (stage / "device.json").write_text(json.dumps(metadata))
        if mode == "auto":
            (stage / "partial.png").write_bytes(b"unfinished")
            raise blender.RenderError("CUDA out of memory")
        assert not list(stage.glob("*.png"))
        (stage / "frame-0001.png").write_bytes(b"cpu")

    monkeypatch.setattr(blender, "_render_shot", attempt)
    out = blender.render(tmp_path, packet(*content, frame=1) | {"device": "auto"})
    assert calls == ["auto", "cpu"]
    assert out["device"]["selected"] == "cpu"
    assert out["device"]["requested"] == "auto"
    assert "CUDA out of memory" in out["device"]["reason"]
    assert [p.name for p in (tmp_path / out["path"]).iterdir()] == ["frame-0001.png"]


@pytest.mark.parametrize("device", ["cuda", "cpu", "auto"])
def test_no_retry_for_strict_device_or_cpu_failure(
    tmp_path, monkeypatch, content, device
):
    calls = []

    def fail(stage, temp, shot):
        calls.append(shot["device"])
        (stage / "device.json").write_text(
            json.dumps(dict(requested=device, selected="cpu", devices=[]))
        )
        raise blender.RenderError("failed")

    monkeypatch.setattr(blender, "_render_shot", fail)
    with pytest.raises(blender.RenderError, match="failed"):
        blender.render(tmp_path, packet(*content, frame=1) | {"device": device})
    assert calls == [device]
    assert not list((tmp_path / "outputs").glob("preview-*"))


@pytest.mark.parametrize(
    "receipt",
    [
        None,
        dict(requested="cuda", selected="cpu", devices=[]),
        dict(requested="cuda", selected="cuda", devices=[]),
    ],
)
def test_strict_cuda_requires_named_gpu(tmp_path, monkeypatch, content, receipt):
    def fake(stage, temp, shot):
        if receipt is not None:
            (stage / "device.json").write_text(json.dumps(receipt))

    monkeypatch.setattr(blender, "_render_shot", fake)
    with pytest.raises(blender.RenderError, match="device"):
        blender.render(tmp_path, packet(*content, frame=1) | {"device": "cuda"})
    assert not list((tmp_path / "outputs").glob("preview-*"))

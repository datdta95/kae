from hashlib import sha256
import json
from pathlib import Path
from shutil import which
import subprocess
from types import SimpleNamespace

import pytest

from kae.backends import blender
from kae.backends.blender.devices import configure_device


class Preferences:
    compute_device_type = "NONE"

    def __init__(self, *devices):
        self.devices = devices

    def get_devices_for_type(self, backend):
        assert self.compute_device_type == backend == "CUDA"
        return self.devices


def setup(*devices):
    cycles = SimpleNamespace(device="GPU")
    addons = {"cycles": SimpleNamespace(preferences=Preferences(*devices))}
    return cycles, addons


def test_cpu_never_touches_addon_preferences():
    cycles = SimpleNamespace(device="GPU")
    selection = configure_device(cycles, None, "cpu")
    assert cycles.device == "CPU"
    assert selection == dict(requested="cpu", selected="cpu", devices=[], reason=None)


@pytest.mark.parametrize("request_mode", ["auto", "cuda"])
def test_cuda_enables_only_cuda_devices(request_mode):
    cpu = SimpleNamespace(type="CPU", name="CPU", use=True)
    first = SimpleNamespace(type="CUDA", name="GeForce 1", use=False)
    second = SimpleNamespace(type="CUDA", name="GeForce 2", use=False)
    cycles, addons = setup(cpu, first, second)
    selection = configure_device(cycles, addons, request_mode)
    assert cycles.device == "GPU"
    assert not cpu.use and first.use and second.use
    assert selection == dict(
        requested=request_mode,
        selected="cuda",
        devices=["GeForce 1", "GeForce 2"],
        reason=None,
    )


def test_auto_falls_back_if_only_cpu_enumerated():
    cycles, addons = setup(SimpleNamespace(type="CPU", name="CPU", use=False))
    selection = configure_device(cycles, addons, "auto")
    assert cycles.device == "CPU"
    assert selection == dict(
        requested="auto",
        selected="cpu",
        devices=[],
        reason="Blender did not enumerate a CUDA device",
    )
    with pytest.raises(RuntimeError, match="CUDA required"):
        configure_device(cycles, addons, "cuda")


def test_auto_handles_blender_enumeration_errors():
    class BrokenPreferences(Preferences):
        def get_devices_for_type(self, backend):
            raise RuntimeError("could not load\nCUDA driver")

    cycles = SimpleNamespace(device="CPU")
    addons = {"cycles": SimpleNamespace(preferences=BrokenPreferences())}
    selection = configure_device(cycles, addons, "auto")
    assert cycles.device == "CPU"
    assert selection == dict(
        requested="auto",
        selected="cpu",
        devices=[],
        reason="Blender CUDA setup failed: could not load CUDA driver",
    )
    with pytest.raises(RuntimeError, match="CUDA required.*could not load CUDA driver"):
        configure_device(cycles, addons, "cuda")


def test_unknown_device_is_rejected():
    with pytest.raises(ValueError, match="Invalid Cycles device"):
        configure_device(SimpleNamespace(), {}, "opengl")


@pytest.mark.skipif(not which("blender"), reason="Blender integration")
@pytest.mark.parametrize(
    "mode", ["default", "failed-render", "workbench", "queue", "blocked-marker"]
)
def test_blender_driver_publishes_metadata_before_cycles_render(tmp_path, mode):
    driver = Path(blender.__file__).with_name("driver.py")
    settings = dict(
        resolution=[16, 16],
        samples=1,
        background=[0.12, 0.2, 0.33],
        camera=dict(position=[0, -3, 2], target=[0, 0, 0], lens_mm=48),
    )
    packet = dict(profile="cycles_movie", fps=24, seed=0, objects=[], settings=settings)
    packet["frames"] = [{"number": 1, "transforms": {}}]
    metadata = tmp_path / "device.json"
    old_temps = []
    if mode == "failed-render":
        packet["device"] = "cpu"
        packet["frames"][0]["transforms"] = {"absent": {}}
    elif mode == "workbench":
        packet["profile"] = "studio"
        packet["device"] = "invalid-cycles-device"
        # A missing object proves Workbench reached the frame loop without selection.
        packet["frames"][0]["transforms"] = {"absent": {}}
    elif mode in ("queue", "blocked-marker"):
        packet.update(device="cpu", queue_shot=1, checkpoint=True)
        metadata = tmp_path / "device-0001.json"
        sentinel = tmp_path / "unrelated"
        sentinel.write_text("preserve")
        old_temps = [metadata.with_suffix(".tmp"), tmp_path / "frame-0001.part"]
        for path in old_temps:
            path.symlink_to(sentinel)
        if mode == "blocked-marker":
            metadata.mkdir()
    (tmp_path / "packet.json").write_text(json.dumps(packet), encoding="utf-8")
    result = subprocess.run(
        [
            "blender",
            "--background",
            "--factory-startup",
            "--disable-autoexec",
            "--offline-mode",
            "--threads",
            "2",
            "--python-exit-code",
            "1",
            "--python",
            str(driver),
            "--",
            str(tmp_path),
        ],
        capture_output=True,
        text=True,
        timeout=40,
    )
    output = result.stdout + result.stderr
    png = tmp_path / "frame-0001.png"
    if mode in ("queue", "blocked-marker"):
        assert sentinel.read_text() == "preserve"
        assert all(path.is_symlink() for path in old_temps)
        assert list(tmp_path.glob("*.tmp")) == [old_temps[0]]
    if mode == "blocked-marker":
        assert result.returncode == 1 and "IsADirectoryError" in output, output
        assert metadata.is_dir() and not png.exists()
        return
    if mode in ("default", "queue"):
        assert result.returncode == 0, output
        blender.verify_png(png, [16, 16])
    else:
        assert result.returncode == 1 and "KeyError: 'absent'" in output, output
        assert not png.exists()
    if mode == "workbench":
        assert not metadata.exists()
    else:
        proof = json.loads(metadata.read_text(encoding="utf-8"))
        if mode == "queue":
            assert proof.pop("signature")
            assert (
                png.with_suffix(".sha256").read_text()
                == sha256(png.read_bytes()).hexdigest()
            )
        assert proof == dict(requested="cpu", selected="cpu", devices=[], reason=None)

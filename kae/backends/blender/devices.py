"""Select a Cycles backend with the preferences from a Blender process."""

from typing import Any, Literal, TypedDict


class DeviceSelection(TypedDict):
    requested: Literal["cpu", "auto", "cuda"]
    selected: Literal["cpu", "cuda"]
    devices: list[str]
    reason: str | None


def configure_device(cycles: Any, addons: Any, requested: str) -> DeviceSelection:
    """Prefer enumerated CUDA GPUs for auto; honor explicit CPU or CUDA."""
    if requested not in ("cpu", "auto", "cuda"):
        raise ValueError(f"Invalid Cycles device {requested!r}; use cpu, auto or cuda")
    cycles.device = "CPU"
    if requested == "cpu":
        return dict(requested="cpu", selected="cpu", devices=[], reason=None)

    reason = "Blender did not enumerate a CUDA device"
    try:
        preferences = addons["cycles"].preferences
        preferences.compute_device_type = "CUDA"
        available = preferences.get_devices_for_type("CUDA")
        names = [device.name for device in available if device.type == "CUDA"]
        if names:
            for device in available:
                device.use = device.type == "CUDA"
            cycles.device = "GPU"
            return dict(
                requested=requested, selected="cuda", devices=names, reason=None
            )
    except (
        AttributeError,
        KeyError,
        OSError,
        RuntimeError,
        TypeError,
        ValueError,
    ) as exc:
        detail = " ".join(str(exc).split())[:160]
        reason = (
            f"Blender CUDA setup failed: {detail}"
            if detail
            else "Blender CUDA setup failed"
        )

    if requested == "cuda":
        raise RuntimeError(f"CUDA required: {reason}")
    return dict(requested="auto", selected="cpu", devices=[], reason=reason)

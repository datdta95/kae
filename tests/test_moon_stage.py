"""Validate the offline scene builder independently of Blender."""

from array import array
from pathlib import Path
import wave

import pytest

from examples.moon_stage import envelope, garden


def test_envelope_at_fractional_frame_boundary(tmp_path: Path) -> None:
    wav = tmp_path / "test.wav"
    with wave.open(str(wav), "wb") as out:
        out.setparams((1, 2, 22050, 0, "NONE", ""))
        out.writeframes(array("h", [0] * 918 + [-1024] * 919 + [256]).tobytes())
    assert envelope(wav) == [0, 1, 0.5]
    with pytest.raises(ValueError):
        envelope(wav, 0)


def test_silence_and_stereo(tmp_path: Path) -> None:
    wav = tmp_path / "silent.wav"
    for channels in (1, 2):
        with wave.open(str(wav), "wb") as out:
            out.setparams((channels, 2, 24000, 0, "NONE", ""))
            out.writeframes(bytes(2000 * channels))
        if channels == 1:
            assert envelope(wav) == [0]
        else:
            with pytest.raises(ValueError, match="mono"):
                envelope(wav)


def test_garden_is_reusable() -> None:
    def scene(seed: int) -> list:
        parts = []
        garden(lambda *a, **kw: parts.append((a, kw)), seed)
        return parts

    assert scene(71) == scene(71) != scene(12)

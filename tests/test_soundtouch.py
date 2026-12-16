"""Exercise optional local audio rendering without a model or remote server."""

from array import array
import ctypes
from math import pi, sin
from shutil import which
import wave

import pytest

from kae.backends import soundtouch
from kae.backends.blender import RenderError


def test_optional_library(monkeypatch):
    def missing(name):
        raise OSError(name)

    monkeypatch.setattr(ctypes, "CDLL", missing)
    with pytest.raises(RenderError, match="libsoundtouch1"):
        soundtouch._library()


def test_soundtouch_tone(tmp_path):
    if not which("ffmpeg"):
        pytest.skip("FFmpeg unavailable")
    try:
        ctypes.CDLL("libSoundTouchDll.so.1")
    except OSError:
        pytest.skip("libsoundtouch1 unavailable")
    source = tmp_path / "tone.wav"
    with wave.open(str(source), "wb") as wav:
        wav.setparams((1, 2, 24000, 0, "NONE", ""))
        wav.writeframes(
            array(
                "h", (int(8000 * sin(2 * pi * 220 * i / 24000)) for i in range(24000))
            )
        )
    target = tmp_path / "changed.wav"
    soundtouch.render(source, target, 12, 1.25, 38400)
    with wave.open(str(target)) as wav:
        assert wav.getparams()[:4] == (2, 2, 48000, 38400)
        samples = array("h", wav.readframes(38400))[::2]
    central = samples[4800:28800]
    crossings = sum(a <= 0 < b for a, b in zip(central, central[1:]))
    assert 210 <= crossings <= 230

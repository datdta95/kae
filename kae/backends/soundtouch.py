"""Optional Debian SoundTouch C binding for bounded stereo voice previews."""

import ctypes as c
from pathlib import Path
import subprocess
import wave

from .audio import RATE
from .blender import RenderError

_BLOCK = 4096
_STEREO = c.c_int16 * (2 * _BLOCK)


def _library() -> c.CDLL:
    handle = c.c_void_p
    samples = c.POINTER(c.c_int16)
    signatures = {
        "createInstance": (handle,),
        "destroyInstance": (None, handle),
        "setChannels": (None, handle, c.c_uint),
        "setSampleRate": (None, handle, c.c_uint),
        "setPitchSemiTones": (None, handle, c.c_float),
        "setTempo": (None, handle, c.c_float),
        "putSamples_i16": (None, handle, samples, c.c_uint),
        "receiveSamples_i16": (c.c_uint, handle, samples, c.c_uint),
        "flush": (None, handle),
    }
    try:
        lib = c.CDLL("libSoundTouchDll.so.1")
        for name, (result, *arguments) in signatures.items():
            func = getattr(lib, "soundtouch_" + name)
            func.argtypes = arguments
            func.restype = result
        return lib
    except (OSError, AttributeError) as exc:
        raise RenderError("SoundTouch requires Debian libsoundtouch1") from exc


def render(
    source: Path, output: Path, pitch: float, tempo: float, samples: int
) -> None:
    """Convert validated input to 48 kHz and process interleaved PCM in blocks."""
    if not (-12 <= pitch <= 12 and 0.5 <= tempo <= 2 and 1 <= samples <= 20 * RATE):
        raise RenderError("Invalid SoundTouch preview parameters")
    lib = _library()
    try:
        pcm = subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-nostdin",
                "-xerror",
                "-protocol_whitelist",
                "file",
                "-f",
                "wav",
                "-i",
                str(source),
                "-map",
                "0:a:0",
                "-t",
                "40",
                "-ar",
                str(RATE),
                "-ac",
                "2",
                "-f",
                "s16le",
                "pipe:1",
            ],
            capture_output=True,
            check=True,
            timeout=60,
        ).stdout
    except (OSError, subprocess.SubprocessError) as exc:
        raise RenderError(
            "SoundTouch input conversion requires FFmpeg and a valid WAV"
        ) from exc
    if not pcm or len(pcm) % 4:
        raise RenderError("Incomplete SoundTouch input")
    handle = lib.soundtouch_createInstance()
    if not handle:
        raise RenderError("Could not initialize SoundTouch")
    try:
        lib.soundtouch_setSampleRate(handle, RATE)
        lib.soundtouch_setChannels(handle, 2)
        lib.soundtouch_setPitchSemiTones(handle, pitch)
        lib.soundtouch_setTempo(handle, tempo)
        buffer = _STEREO()
        remaining = samples
        with output.open("xb") as dest, wave.open(dest, "wb") as wav:
            wav.setparams((2, 2, RATE, 0, "NONE", ""))

            def drain() -> None:
                nonlocal remaining
                while remaining:
                    n = lib.soundtouch_receiveSamples_i16(
                        handle, buffer, min(_BLOCK, remaining)
                    )
                    if not n:
                        return
                    wav.writeframesraw(bytes(buffer)[: 4 * n])
                    remaining -= n

            for offset in range(0, len(pcm), 4 * _BLOCK):
                block = pcm[offset : offset + 4 * _BLOCK]
                c.memmove(buffer, block, len(block))
                lib.soundtouch_putSamples_i16(handle, buffer, len(block) // 4)
                drain()
            lib.soundtouch_flush(handle)
            drain()
            if remaining > _BLOCK:
                raise RenderError("SoundTouch produced too few samples")
            wav.writeframesraw(bytes(4 * remaining))
    finally:
        lib.soundtouch_destroyInstance(handle)

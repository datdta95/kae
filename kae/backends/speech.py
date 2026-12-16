"""Optional recording helper for Debian's conventional eSpeak NG library."""

import argparse
import ctypes as c
from pathlib import Path
import sys
import json
import wave


class Event(c.Structure):
    _fields_ = [
        ("kind", c.c_int),
        ("uid", c.c_uint),
        ("position", c.c_int),
        ("length", c.c_int),
        ("ms", c.c_int),
        ("sample", c.c_int),
        ("user", c.c_void_p),
        ("symbol", c.c_char * 8),
    ]


def synthesize(
    language: str, text: str, speed: int, pitch: int = 50, spread: int = 50
) -> tuple[int, bytes, list[dict]]:
    phones = []
    lib = c.CDLL("libespeak-ng.so.1")
    # AUDIO_OUTPUT_SYNCHRONOUS forwards signed 16-bit samples to the callback.
    rate = lib.espeak_Initialize(2, 0, None, 1)
    if rate <= 0 or lib.espeak_SetVoiceByName(language.encode("ascii")):
        raise RuntimeError("Install libespeak-ng1 and espeak-ng-data for this voice")
    pcm = bytearray()

    @c.CFUNCTYPE(c.c_int, c.c_void_p, c.c_int, c.c_void_p)
    def collect(buffer: int, count: int, events: int) -> int:
        if events:
            for event in c.cast(events, c.POINTER(Event)):
                if event.kind == 0:
                    break
                if event.kind == 7:
                    phones.append(
                        dict(ms=event.ms, phone=event.symbol.decode("utf8", "replace"))
                    )
        if buffer and count > 0:
            pcm.extend(c.string_at(buffer, count * 2))
        return 0

    lib.espeak_SetSynthCallback(collect)
    if any(
        lib.espeak_SetParameter(k, v, 0)
        for k, v in ((1, speed), (3, pitch), (4, spread))
    ):
        raise RuntimeError("Cannot set speech rate")
    data = text.encode("utf-8")
    # Plain UTF-8, with markup disabled.
    if (
        lib.espeak_Synth(data, c.c_size_t(len(data) + 1), 0, 1, 0, 1, None, None)
        or not pcm
    ):
        raise RuntimeError("No speech produced")
    return rate, bytes(pcm), phones


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    languages = (
        "vi",
        "vi-vn-x-central",
        "vi-vn-x-south",
        "en",
        "en-us",
        "en-gb-scotland",
        "en-029",
        "en-gb-x-gbclan",
        "en-gb-x-gbcwmd",
        "en-gb-x-rp",
        "en-us-nyc",
    )
    variants = (
        "",
        "+f1",
        "+f2",
        "+f3",
        "+f4",
        "+f5",
        "+m1",
        "+m2",
        "+m3",
        "+m4",
        "+m5",
        "+m6",
        "+m7",
    )
    parser.add_argument(
        "language", choices=[lang + v for lang in languages for v in variants]
    )
    parser.add_argument("output", type=Path)
    parser.add_argument("--pitch", type=int, default=50, choices=range(101))
    parser.add_argument("--spread", type=int, default=50, choices=range(101))
    parser.add_argument("--speed", type=int, default=162)
    parser.add_argument(
        "--phonemes", action="store_true", help="Write timed phonemes to stdout as JSON"
    )
    args = parser.parse_args()
    text = sys.stdin.read(501).strip()
    if not text or len(text) > 500 or "\0" in text or not 80 <= args.speed <= 350:
        parser.error("Expected 1–500 characters and 80–350 words per minute")
    try:
        rate, pcm, phones = synthesize(
            args.language, text, args.speed, args.pitch, args.spread
        )
        with args.output.open("xb") as out, wave.open(out, "wb") as wav:
            wav.setparams((1, 2, rate, 0, "NONE", ""))
            wav.writeframes(pcm)
        if args.phonemes:
            print(json.dumps(phones, ensure_ascii=False))
    except (OSError, RuntimeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()

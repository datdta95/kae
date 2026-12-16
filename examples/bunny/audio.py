"""Prepare the English Bunny dialogue and subtitle track with local eSpeak NG."""

import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from textwrap import fill, wrap
import wave

ROOT = Path(__file__).resolve().parent
SPEECH = ROOT.parent / "speech.py"
BOUNDARIES = (0, 50, 100, 155, 215, 275, 300)
RATE = 24_000
MIN_TEMPO = 0.88
MAX_TEMPO = 1.30
MARGIN = int(0.7 * RATE)
MIN_GAP = int(0.4 * RATE)
MAX_GAP = int(3.2 * RATE)

# eSpeak voice, baseline words per minute, pitch shift in semitones.
VOICES = {
    "narrator": ("en-gb-x-rp", 148, -1),
    "bunny": ("en-us", 154, 2),
    "teddy": ("en-gb-scotland", 141, -3),
    "star": ("en-us-nyc", 147, 4),
}


@dataclass(frozen=True)
class Line:
    speaker: str
    text: str


@dataclass(frozen=True)
class Recording:
    line: Line
    path: Path
    rate: int
    samples: int


def read_script(path: Path) -> list[list[Line]]:
    scenes: list[list[Line]] = []
    for number, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        text = raw.strip()
        if not text:
            continue
        if text.startswith("#"):
            scenes.append([])
        else:
            speaker, _, words = text.partition("|")
            if not scenes or speaker not in VOICES or not words.strip() or "\0" in text:
                raise ValueError(
                    f"{path}:{number}: expected speaker|text after a scene heading"
                )
            scenes[-1].append(Line(speaker, words))
    if len(scenes) != len(BOUNDARIES) - 1 or any(not scene for scene in scenes):
        raise ValueError("The transcript must have six nonempty scenes")
    return scenes


def run(command: list[str], *, text: str | None = None) -> None:
    result = subprocess.run(
        command, input=text, capture_output=True, text=True, timeout=60
    )
    if result.returncode:
        raise RuntimeError(
            result.stderr.strip() or f"{command[0]} exited {result.returncode}"
        )


def synthesize(line: Line, folder: Path, index: int) -> Recording:
    voice, speed, _ = VOICES[line.speaker]
    chunks = wrap(line.text, width=500, break_long_words=False, break_on_hyphens=False)
    if any(len(chunk) > 500 for chunk in chunks):
        raise ValueError("A word exceeds the eSpeak helper's 500-character limit")
    pcm = bytearray()
    source_rate = 0
    for i, chunk in enumerate(chunks):
        path = folder / f"speech-{index}-{i}.wav"
        run(
            [sys.executable, str(SPEECH), voice, str(path), "--speed", str(speed)],
            text=chunk,
        )
        with wave.open(str(path), "rb") as audio:
            if audio.getnchannels() != 1 or audio.getsampwidth() != 2:
                raise ValueError(f"Unexpected WAV from eSpeak NG for {line.speaker}")
            if source_rate and audio.getframerate() != source_rate:
                raise ValueError("eSpeak sample rate changed during a line")
            source_rate = audio.getframerate()
            pcm.extend(audio.readframes(audio.getnframes()))
    source = folder / f"source-{index}.wav"
    with wave.open(str(source), "wb") as wav:
        wav.setparams((1, 2, source_rate, 0, "NONE", ""))
        wav.writeframes(pcm)
    return Recording(line, source, source_rate, len(pcm) // 2)


def process(recording: Recording, tempo: float) -> bytes:
    _, _, semitones = VOICES[recording.line.speaker]
    pitch_rate = round(recording.rate * 2 ** (semitones / 12))
    tempo_filter = tempo * recording.rate / pitch_rate
    source = recording.path
    output = source.with_suffix(".pcm")
    filters = f"asetrate={pitch_rate},aresample={RATE},atempo={tempo_filter:.8f}"
    run(
        [
            "ffmpeg",
            "-nostdin",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-threads",
            "1",
            "-filter_threads",
            "1",
            "-i",
            str(source),
            "-af",
            filters,
            "-ac",
            "1",
            "-ar",
            str(RATE),
            "-f",
            "s16le",
            str(output),
        ]
    )
    pcm = output.read_bytes()
    if not pcm or len(pcm) % 2:
        raise RuntimeError(
            f"Empty or invalid resampled speech for {recording.line.speaker}"
        )
    return pcm


def fit(recordings: list[Recording], scene_samples: int) -> tuple[list[bytes], int]:
    gaps = len(recordings) - 1
    speech_budget = scene_samples - 2 * MARGIN - gaps * MIN_GAP
    preferred_budget = scene_samples - 2 * MARGIN - gaps * int(1.45 * RATE)
    if speech_budget <= 0:
        raise ValueError("Too many lines for the scene's minimum pauses")
    natural_samples = sum(r.samples / r.rate * RATE for r in recordings)
    if natural_samples > speech_budget:
        tempo = min(MAX_TEMPO, natural_samples / speech_budget)
    elif natural_samples < preferred_budget:
        tempo = max(MIN_TEMPO, natural_samples / preferred_budget)
    else:
        tempo = 1.0
    while True:
        speech = [process(r, tempo) for r in recordings]
        actual_samples = sum(len(pcm) // 2 for pcm in speech)
        if actual_samples <= speech_budget:
            gap = min(
                MAX_GAP, (scene_samples - 2 * MARGIN - actual_samples) // max(1, gaps)
            )
            return speech, gap
        if tempo >= MAX_TEMPO:
            raise ValueError("Speech exceeds the scene even at the maximum clear tempo")
        tempo = min(MAX_TEMPO, tempo * max(1.03, actual_samples / speech_budget))


def srt_time(sample: int) -> str:
    ms = round(sample * 1000 / RATE)
    seconds, ms = divmod(ms, 1000)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02}:{minutes:02}:{seconds:02},{ms:03}"


def prepare(script: Path, output: Path) -> None:
    scenes = read_script(script)
    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".dialogue-", dir=output) as temporary:
        stage = Path(temporary)
        entries = []
        subtitles = []
        cursor = 0
        wav_path = stage / "dialogue.wav"
        with wave.open(str(wav_path), "wb") as wav:
            wav.setparams((1, 2, RATE, 0, "NONE", ""))
            for scene, (a, b) in zip(
                scenes, zip(BOUNDARIES, BOUNDARIES[1:]), strict=True
            ):
                recordings = [
                    synthesize(line, stage, len(entries) + i)
                    for i, line in enumerate(scene)
                ]
                try:
                    speech, gap = fit(recordings, (b - a) * RATE)
                except ValueError as exc:
                    raise ValueError(f"Scene {a}–{b}s: {exc}") from exc
                at = a * RATE + MARGIN
                for line, pcm in zip(scene, speech, strict=True):
                    end = at + len(pcm) // 2
                    wav.writeframesraw(bytes((at - cursor) * 2))
                    wav.writeframesraw(pcm)
                    entries.append(
                        dict(
                            start=at / RATE,
                            end=end / RATE,
                            speaker=line.speaker,
                            text=line.text,
                        )
                    )
                    caption = fill(
                        line.text,
                        width=46,
                        break_long_words=False,
                        break_on_hyphens=False,
                    )
                    subtitles.append(
                        f"{len(entries)}\n{srt_time(at)} --> {srt_time(end)}\n{caption}\n"
                    )
                    cursor, at = end, end + gap
            wav.writeframesraw(bytes((BOUNDARIES[-1] * RATE - cursor) * 2))
        (stage / "lines.json").write_text(
            json.dumps(entries, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        (stage / "bunny.en.srt").write_text("\n".join(subtitles), encoding="utf-8")
        for name in ("dialogue.wav", "bunny.en.srt", "lines.json"):
            (stage / name).replace(output / name)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--script", type=Path, default=ROOT / "story.txt")
    parser.add_argument("--output", type=Path, default=Path("/tmp/bunny"))
    args = parser.parse_args()
    try:
        prepare(args.script, args.output)
    except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()

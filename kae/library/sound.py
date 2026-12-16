"""Intake and edit externally supplied recordings using local software."""

from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
import json
from math import sqrt
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from typing import Literal
import wave

from pydantic import Field, model_validator

from ..backends.audio import RATE, _decode, _read_source, RenderError
from ..core.project import Conflict
from ..core.validation import Invalid, Text, Version
from ..render.timeline import Cue, Phoneme, Speech
from ..scene.geometry import Data
from ..scene.model import Digest

_FPS = 24
_MAX_PREVIEW_SAMPLES = 20 * RATE


class AudioProfile(Data):
    """Reusable parameters for processing an existing recording."""

    schema_version: Version
    id: Text
    name: Text
    pitch_semitones: float = Field(default=0, ge=-12, le=12)
    tempo: float = Field(default=1, ge=0.5, le=2)
    gain: float = Field(default=1, ge=0, le=4)
    processor: Literal["ffmpeg", "rubberband", "soundtouch"] = "ffmpeg"
    tags: list[Text] = Field(default_factory=list, max_length=32)
    description: Text | None = None


class VoiceProfile(AudioProfile):
    language: Literal["vi", "en"] | None = None


class SoundProfile(AudioProfile):
    pass


class SpeechInput(Data):
    actor: Text
    language: Literal["vi", "en"]
    text: Text
    phonemes: list[Phoneme] = Field(default_factory=list, max_length=4096)

    @model_validator(mode="after")
    def check_order(self) -> "SpeechInput":
        if any(a.ms > b.ms for a, b in zip(self.phonemes, self.phonemes[1:])):
            raise ValueError("Phoneme times must be nondecreasing")
        return self


class AudioIntake(Data):
    schema_version: Version
    file: Text
    sha256: Digest | None = None
    start_frame: int = Field(default=1, ge=1, le=480)
    gain: float = Field(default=1, ge=0, le=4)
    loop: bool = False
    speech: SpeechInput | None = None

    @model_validator(mode="after")
    def check_speech(self) -> "AudioIntake":
        if self.speech and (self.loop or not self.gain):
            raise ValueError("Speech cues require nonzero gain and cannot loop")
        return self


@dataclass(frozen=True)
class _Recording:
    checksum: str
    rate: int
    channels: int
    width: int
    samples: int
    active: tuple[int, int] | None

    @property
    def duration_frames(self) -> int:
        return (self.samples * _FPS + self.rate - 1) // self.rate


def _analyze(data: bytes, filename: str, checksum: str | None = None) -> _Recording:
    pcm = _decode(data, filename, resample_high_rate=False)
    with wave.open(BytesIO(data), "rb") as source:
        count, rate = source.getnframes(), source.getframerate()
        width = source.getsampwidth()
    levels = []
    for n in range((pcm.frames * _FPS + pcm.rate - 1) // pcm.rate):
        start = n * pcm.rate // _FPS * pcm.channels
        limit = min(pcm.frames, (n + 1) * pcm.rate // _FPS) * pcm.channels
        samples = pcm.samples[start:limit]
        levels.append(sqrt(sum(v * v for v in samples) / len(samples)) * pcm.multiplier)
    threshold = max(128, max(levels) * 0.08)
    active = [i for i, level in enumerate(levels) if level >= threshold]
    return _Recording(
        checksum if checksum is not None else sha256(data).hexdigest(),
        rate,
        pcm.channels,
        width,
        count,
        (active[0], active[-1]) if active else None,
    )


def _source(root: Path, request: AudioIntake) -> tuple[bytes, _Recording]:
    try:
        data = _read_source(root, request.file)
        checksum = sha256(data).hexdigest()
        if request.sha256 is not None and request.sha256 != checksum:
            raise Invalid("WAV SHA-256 mismatch", "stdin", "/sha256")
        recording = _analyze(data, request.file, checksum)
    except RenderError as exc:
        raise Invalid(str(exc), "stdin", "/file") from exc
    if request.speech and request.speech.phonemes:
        end_ms = request.speech.phonemes[-1].ms
        if end_ms * recording.rate > recording.samples * 1000:
            raise Invalid(
                "Phoneme time exceeds WAV duration", "stdin", "/speech/phonemes"
            )
    return data, recording


def _result(
    file: str,
    recording: _Recording,
    request: AudioIntake,
    *,
    tempo: float = 1,
    gain: float = 1,
) -> dict:
    actual_gain = request.gain * gain
    if actual_gain > 4 or (request.speech and not actual_gain):
        raise Invalid(
            "Combined cue gain must be in [0, 4] and nonzero for speech",
            "stdin",
            "/gain",
        )
    window = (
        {
            "start_frame": request.start_frame + recording.active[0],
            "end_frame": request.start_frame + recording.active[1],
        }
        if recording.active is not None
        else None
    )
    speech = None
    if request.speech:
        if not window:
            raise Invalid("No active speech found in recording", "stdin", "/speech")
        if window["end_frame"] > 480:
            raise Invalid(
                "Speech window exceeds 480 timeline frames", "stdin", "/speech"
            )
        end_ms = recording.samples * 1000 // recording.rate
        phones = [
            Phoneme(ms=min(round(phone.ms / tempo), end_ms), phone=phone.phone)
            for phone in request.speech.phonemes
        ]
        speech = Speech(
            **request.speech.model_dump(exclude={"phonemes"}), **window, phonemes=phones
        )
    cue = Cue(
        file=file,
        sha256=recording.checksum,
        start_frame=request.start_frame,
        gain=actual_gain,
        loop=request.loop,
        speech=speech,
    )
    return {
        "file": file,
        "sha256": recording.checksum,
        "sample_rate": recording.rate,
        "channels": recording.channels,
        "duration_seconds": recording.samples / recording.rate,
        "duration_frames": recording.duration_frames,
        "speech_window": window,
        "cue": cue.model_dump(mode="json", exclude_none=True),
    }


def intake(root: Path, request: AudioIntake) -> dict:
    """Validate an existing WAV and generate a directly usable timeline cue."""
    _, recording = _source(root, request)
    return _result(request.file, recording, request)


def _filters(profile: AudioProfile, samples: int) -> str:
    pitch = 2 ** (profile.pitch_semitones / 12)
    start = [f"aresample={RATE}"]
    if pitch != 1 or profile.tempo != 1:
        # Provide a short analysis window for time stretching a click, then
        # trim the result to the original requested preview length.
        start.append(f"apad=whole_len={RATE // 4}")
    ending = (f"apad=whole_len={samples}", f"atrim=end_sample={samples}")
    if profile.processor == "rubberband":
        formant = "preserved" if isinstance(profile, VoiceProfile) else "shifted"
        return ",".join(
            (
                *start,
                f"rubberband=tempo={profile.tempo:.12f}:pitch={pitch:.12f}:formant={formant}:pitchq=quality",
                *ending,
            )
        )
    pitch_rate = round(RATE * pitch)
    tempo = profile.tempo * RATE / pitch_rate
    filters = start
    if pitch_rate != RATE:
        filters.extend((f"asetrate={pitch_rate}", f"aresample={RATE}"))
    # Keep each WSOLA tempo stage within its 0.5–2 interpolation range.
    while tempo < 0.5:
        filters.append("atempo=0.5")
        tempo *= 2
    while tempo > 2:
        filters.append("atempo=2")
        tempo /= 2
    if tempo != 1:
        filters.append(f"atempo={tempo:.12f}")
    filters.extend(ending)
    return ",".join(filters)


def _transform(source: Path, output: Path, profile: AudioProfile, samples: int) -> None:
    if profile.processor == "soundtouch":
        from ..backends.soundtouch import render

        render(
            source,
            output,
            pitch=profile.pitch_semitones,
            tempo=profile.tempo,
            samples=samples,
        )
        return
    command = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-nostdin",
        "-n",
        "-xerror",
        "-protocol_whitelist",
        "file",
        "-f",
        "wav",
        "-i",
        str(source),
        "-map",
        "0:a:0",
        "-map_metadata",
        "-1",
        "-filter_threads",
        "1",
        "-af",
        _filters(profile, samples),
        "-c:a",
        "pcm_s16le",
        "-ar",
        str(RATE),
        "-ac",
        "2",
        "-fflags",
        "+bitexact",
        "-f",
        "wav",
        str(output),
    ]
    try:
        result = subprocess.run(
            command, stdin=subprocess.DEVNULL, capture_output=True, timeout=60
        )
    except FileNotFoundError as exc:
        raise RenderError("FFmpeg executable was not found on PATH") from exc
    except subprocess.TimeoutExpired as exc:
        raise RenderError("FFmpeg audio preview timed out") from exc
    if result.returncode:
        detail = result.stderr[-1200:].decode("utf-8", errors="replace").strip()
        raise RenderError(f"FFmpeg audio preview failed: {detail}")


def preview(
    root: Path, request: AudioIntake, profile: VoiceProfile | SoundProfile
) -> dict:
    """Transform a confined input snapshot, then measure the produced cue."""
    if request.speech:
        if isinstance(profile, SoundProfile):
            raise Invalid("Use a voice profile with speech", "stdin", "/speech")
        if profile.language and profile.language != request.speech.language:
            raise Invalid(
                "Voice profile language differs from speech",
                "stdin",
                "/speech/language",
            )
    data, recording = _source(root, request)
    samples = max(1, round(recording.samples * RATE / recording.rate / profile.tempo))
    if samples > _MAX_PREVIEW_SAMPLES:
        raise Invalid(
            "Audio preview exceeds 20 seconds after tempo adjustment", "stdin", "/file"
        )
    outputs = root / "outputs"
    if outputs.is_symlink():
        raise RenderError("outputs must be a workspace directory")
    outputs.mkdir(exist_ok=True)
    kind = "voice" if isinstance(profile, VoiceProfile) else "sound"
    identity = {
        "request": request.model_dump(mode="json") | {"sha256": recording.checksum},
        "kind": kind,
        "profile": profile.model_dump(mode="json"),
    }
    digest = sha256(
        json.dumps(
            identity, sort_keys=True, ensure_ascii=False, separators=(",", ":")
        ).encode()
    ).hexdigest()
    name = f"audio-preview-{digest}.wav"
    destination = outputs / name
    with TemporaryDirectory(dir=outputs.absolute(), prefix=".kae-sound-") as temporary:
        folder = Path(temporary)
        source, staged = folder / "source.wav", folder / "output.wav"
        source.write_bytes(data)
        _transform(source, staged, profile, samples)
        if not staged.is_file():
            raise RenderError("Audio processor did not produce a preview WAV")
        transformed = _analyze(staged.read_bytes(), name)
        if (
            transformed.samples != samples
            or transformed.rate != RATE
            or transformed.channels != 2
            or transformed.width != 2
        ):
            raise RenderError("FFmpeg did not produce the exact preview audio length")
        if recording.active and not transformed.active:
            raise RenderError("FFmpeg produced no active audio from the recording")
        result = _result(
            f"outputs/{name}",
            transformed,
            request,
            tempo=profile.tempo,
            gain=profile.gain,
        )
        try:
            os.link(staged, destination)
        except FileExistsError:
            try:
                existing = _read_source(root, f"outputs/{name}")
            except RenderError as exc:
                raise Conflict("Audio preview path already exists") from exc
            if sha256(existing).hexdigest() != transformed.checksum:
                raise Conflict("Audio preview path contains different bytes")
    return result | {
        "profile": {"kind": kind, "id": profile.id, "processor": profile.processor}
    }

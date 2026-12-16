"""External WAV intake, offline processing and reusable profile contracts."""

from array import array
from hashlib import sha256
from math import sin, tau
from pathlib import Path
import shutil
import subprocess
import wave

import pytest

from kae.backends.audio import mix
from kae.cli import execute, failure, parse
from kae.core.project import Conflict
from kae.core.validation import Invalid
from kae.library.sound import AudioIntake, SoundProfile, intake, preview
from kae.render.timeline import Cue


def _tone(
    path: Path,
    *,
    frames: int = 24,
    rate: int = 48_000,
    leading: int = 2,
    trailing: int = 2,
    level: int = 10_000,
) -> str:
    samples = array(
        "h",
        (
            round(level * sin(tau * 440 * i / rate))
            if leading * rate // 24 <= i < (frames - trailing) * rate // 24
            else 0
            for i in range(frames * rate // 24)
        ),
    )
    with wave.open(str(path), "wb") as wav:
        wav.setparams((1, 2, rate, len(samples), "NONE", ""))
        wav.writeframes(samples.tobytes())
    return sha256(path.read_bytes()).hexdigest()


def _speech(actor: str = "host", language: str = "vi") -> dict:
    return {
        "actor": actor,
        "language": language,
        "text": "Xin chào",
        "phonemes": [{"ms": 200, "phone": "a"}, {"ms": 500, "phone": "o"}],
    }


@pytest.fixture
def cli(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    def command(*args: str, data: dict | None = None) -> dict:
        monkeypatch.setattr("kae.cli.read_object", lambda: data)
        return execute(parse(list(args)), tmp_path)

    return command


def test_library_audio_profile_commands_and_search(cli) -> None:
    profile = {
        "schema_version": 1,
        "id": "warm",
        "name": "A calm narrator",
        "language": "vi",
        "tags": ["ấm áp"],
        "description": "Bản thử",
    }
    assert cli("library", "add", "voice", data=profile)["processor"] == "ffmpeg"
    assert cli("library", "list", "voice")["entries"][0]["id"] == "warm"
    assert cli("library", "search", "voice", "--query", "ấm thử vi")["count"] == 1
    stored = cli("library", "info", "voice", "--asset", "warm")["definition"]
    assert stored | profile == stored
    assert cli("schema", "show", "audio-intake")["schema_version"] == 1
    assert "audio preview sound" in cli("capabilities")["commands"]
    with pytest.raises(Conflict):
        cli("library", "add", "voice", data=profile | {"pitch_semitones": 4})
    with pytest.raises(FileNotFoundError) as exc:
        cli("audio", "preview", "voice", "--asset", "missing", data={})
    assert failure(exc.value)[1]["code"] == "NOT_FOUND"
    with pytest.raises(Invalid):
        cli("library", "add", "sound", data=profile | {"processor": "synthesize"})


def test_wav_intake_builds_checked_timeline_cue(tmp_path: Path, cli) -> None:
    digest = _tone(tmp_path / "voice.wav", frames=12)
    result = cli(
        "audio",
        "intake",
        data={
            "schema_version": 1,
            "file": "voice.wav",
            "sha256": digest,
            "start_frame": 4,
            "speech": _speech() | {"phonemes": [{"ms": 200, "phone": "a"}]},
        },
    )
    assert result["duration_frames"] == 12
    assert result["duration_seconds"] == 0.5
    assert result["speech_window"] == {"start_frame": 6, "end_frame": 13}
    cue = Cue.model_validate(result["cue"])
    assert cue.sha256 == digest and cue.speech is not None
    assert [phone.ms for phone in cue.speech.phonemes] == [200]


def test_intake_reads_full_high_rate_wav_and_reports_low_level_audio(
    tmp_path: Path,
) -> None:
    _tone(tmp_path / "late.wav", rate=96_000, frames=528, leading=492, trailing=2)
    request = AudioIntake(schema_version=1, file="late.wav")
    result = intake(tmp_path, request)
    assert (result["sample_rate"], result["duration_frames"]) == (96000, 528)
    assert result["speech_window"] == {"start_frame": 493, "end_frame": 526}
    with pytest.raises(Invalid, match="480 timeline frames"):
        intake(
            tmp_path,
            AudioIntake.model_validate(request.model_dump() | {"speech": _speech()}),
        )

    _tone(tmp_path / "quiet.wav", frames=1, leading=0, trailing=0, level=1)
    assert (
        intake(tmp_path, AudioIntake(schema_version=1, file="quiet.wav"))[
            "speech_window"
        ]
        is None
    )


def test_invalid_paths_checksums_and_overlength_are_structured(
    tmp_path: Path, cli
) -> None:
    digest = _tone(tmp_path / "voice.wav", frames=264)
    (tmp_path / "alias.wav").symlink_to(tmp_path / "voice.wav")
    root = {"schema_version": 1, "file": "voice.wav"}
    for patch, pointer in [
        ({"file": "alias.wav"}, "/file"),
        ({"file": "../voice.wav"}, "/file"),
        ({"sha256": "0" * 64}, "/sha256"),
        (
            {"speech": _speech() | {"phonemes": [{"ms": 12000, "phone": "a"}]}},
            "/speech/phonemes",
        ),
    ]:
        with pytest.raises(Invalid) as exc:
            cli("audio", "intake", data=root | patch)
        assert failure(exc.value)[1]["code"] == "VALIDATION_FAILED"
        assert exc.value.pointer == pointer
    cli(
        "library",
        "add",
        "sound",
        data={"schema_version": 1, "id": "slow", "name": "Slow", "tempo": 0.5},
    )
    with pytest.raises(Invalid, match="exceeds 20 seconds"):
        cli(
            "audio",
            "preview",
            "sound",
            "--asset",
            "slow",
            data=root | {"sha256": digest},
        )
    assert not (tmp_path / "outputs").exists()


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="FFmpeg integration")
def test_real_preview_retimes_cue_and_is_pinned_per_request(
    tmp_path: Path, cli
) -> None:
    source_digest = _tone(tmp_path / "voice.wav", frames=48)
    profile = {
        "schema_version": 1,
        "id": "bright",
        "name": "Bright",
        "language": "vi",
        "pitch_semitones": 4,
        "tempo": 1.25,
        "gain": 0.8,
    }
    cli("library", "add", "voice", data=profile)
    request = {
        "schema_version": 1,
        "file": "voice.wav",
        "sha256": source_digest,
        "start_frame": 3,
        "speech": _speech(),
    }
    args = ("audio", "preview", "voice", "--asset", "bright")
    result = cli(*args, data=request)
    assert result["duration_seconds"] == 1.6
    assert result["profile"] == {"kind": "voice", "id": "bright", "processor": "ffmpeg"}
    assert result == cli(*args, data=request)
    other = cli(*args, data=request | {"speech": _speech("guest")})
    assert other["file"] != result["file"] and other["sha256"] == result["sha256"]
    cue = Cue.model_validate(result["cue"])
    assert cue.gain == 0.8 and cue.speech is not None
    assert [key.ms for key in cue.speech.phonemes] == [160, 400]
    path = tmp_path / cue.file
    with wave.open(str(path), "rb") as wav:
        assert wav.getparams()[:4] == (2, 2, 48000, 76800)
        wav.setpos(24000)
        values = array("h", wav.readframes(24000))[::2]
    upward = sum(a <= 0 < b for a, b in zip(values, values[1:]))
    assert upward * 2 == pytest.approx(554, abs=12)
    mixed = mix(tmp_path, [cue.model_dump(exclude={"speech"})], 48, tmp_path)
    assert mixed.is_file()
    assert sha256((tmp_path / "voice.wav").read_bytes()).hexdigest() == source_digest

    path.write_bytes(b"do not overwrite")
    with pytest.raises(Conflict):
        cli(*args, data=request)
    assert path.read_bytes() == b"do not overwrite"


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="FFmpeg integration")
def test_short_ffmpeg_preview_does_not_require_speech(tmp_path: Path) -> None:
    source = tmp_path / "click.wav"
    with wave.open(str(source), "wb") as wav:
        wav.setparams((1, 2, 48000, 1, "NONE", ""))
        wav.writeframes(array("h", [4000]).tobytes())
    result = preview(
        tmp_path,
        AudioIntake(schema_version=1, file=source.name),
        SoundProfile(schema_version=1, id="basic", name="Basic"),
    )
    assert result["duration_seconds"] == 1 / 48000
    assert result["duration_frames"] == 1 and "speech" not in result["cue"]


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="FFmpeg integration")
def test_short_pitch_and_tempo_preserve_active_sound(tmp_path: Path) -> None:
    source = tmp_path / "click.wav"
    with wave.open(str(source), "wb") as wav:
        wav.setparams((1, 2, 48000, 200, "NONE", ""))
        samples = array(
            "h", (round(8000 * sin(tau * 440 * i / 48000)) for i in range(200))
        )
        wav.writeframes(samples.tobytes())
    result = preview(
        tmp_path,
        AudioIntake(schema_version=1, file=source.name),
        SoundProfile(
            schema_version=1, id="quick", name="Quick", pitch_semitones=3, tempo=1.2
        ),
    )
    assert result["duration_seconds"] == 167 / 48000
    assert result["speech_window"] == {"start_frame": 1, "end_frame": 1}


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="FFmpeg integration")
def test_rubberband_preview_when_available(tmp_path: Path) -> None:
    installed = subprocess.run(
        ["ffmpeg", "-hide_banner", "-filters"], capture_output=True, check=True
    )
    if b" rubberband " not in installed.stdout:
        pytest.skip("system FFmpeg lacks the optional Rubber Band filter")
    source = tmp_path / "voice.wav"
    _tone(source, frames=36)
    result = preview(
        tmp_path,
        AudioIntake(schema_version=1, file=source.name),
        SoundProfile(
            schema_version=1,
            id="rb",
            name="Rubber Band",
            processor="rubberband",
            pitch_semitones=-4,
            tempo=1.2,
        ),
    )
    assert result["profile"]["processor"] == "rubberband"
    assert result["duration_seconds"] == 1.25

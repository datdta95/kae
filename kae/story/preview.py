"""Sample a short shot to an independent, non-overwriting video preview."""

from collections import defaultdict
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory, TemporaryFile
import subprocess
import wave
import json
from hashlib import sha256, file_digest
from ..backends.concat import concatenate
from ..backends.audio import _read_source
from ..backends.blender import RenderError
from ..backends.opengl import renderer
from ..core.project import Conflict
from ..core.workspace import _publish_config
from ..production import directory
from . import Story, Take
from .stage import audio_window
from .compile import compile_take
from ..scene import Scene
from ..animation import Animation
from .subtitles import subtitles


class _BatchCache:
    """Keep stable instance order and reuse unchanged vertex attributes per shot."""

    def __init__(self, scene: Scene, animation: Animation):
        materials = {m.id: [*m.color, m.roughness, m.metallic] for m in scene.materials}
        tracks = {track.object_id: track for track in animation.tracks}
        self.groups: dict = defaultdict(list)
        self.animated = []
        for part in scene.objects:
            t = part.transform
            row = t.position + t.rotation_deg + t.scale + materials[part.material_id]
            self.groups[part.primitive].append(row)
            if part.id in tracks:
                self.animated.append((row, tracks[part.id]))

    def sample(self, frame: int) -> dict:
        """Borrow the buffers until the next draw, without retaining previous frames."""
        for row, track in self.animated:
            keys = track.keyframes
            t = (
                keys[frame - 1].transform
                if 0 < frame <= len(keys) and keys[frame - 1].frame == frame
                else track._sample(frame)
            )
            row[:9] = t.position + t.rotation_deg + t.scale
        return self.groups


def batches(scene: Scene, animation: Animation, frame: int) -> dict:
    return _BatchCache(scene, animation).sample(frame)


def _encode(
    folder: Path,
    story: Story,
    shot: Take,
    start: int,
    count: int,
    width: int,
    capacity: int,
) -> str:
    scene, animation, _ = compile_take(story, shot, start, count)
    args = [
        "ffmpeg",
        "-v",
        "error",
        "-nostdin",
        "-n",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{width}x{width * 9 // 16}",
        "-r",
        "24",
        "-i",
        "pipe:0",
    ]
    if story.soundtrack:
        args += ["-i", "sound.wav", "-c:a", "aac", "-ar", "48000", "-ac", "2"]
    args += [
        "-c:v",
        "libx264",
        "-crf",
        "16",
        "-preset",
        "veryfast",
        "-bf",
        "0",
        "-threads",
        "4",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "faststart",
        "movie.mp4",
    ]
    cache = _BatchCache(scene, animation)
    with renderer(width, capacity) as gpu, TemporaryFile() as err:
        with subprocess.Popen(args, cwd=folder, stdin=subprocess.PIPE, stderr=err) as p:
            assert p.stdin
            try:
                with p.stdin:
                    for f in range(start, start + count):
                        camera = (
                            shot.movie.camera_at(f, shot.frames).get("camera")
                            or shot.movie.camera.model_dump()
                        )
                        p.stdin.write(
                            gpu.draw(
                                cache.sample(f - start + 1),
                                camera,
                                shot.movie.background,
                                **(
                                    {"cinema": True, "daylight": shot.daylight}
                                    if shot.cinema
                                    else {}
                                ),
                                **({"studio": True} if shot.studio else {}),
                            )
                        )
            except BrokenPipeError as exc:
                raise RenderError("FFmpeg closed the preview stream") from exc
            if p.wait() != 0:
                err.seek(0)
                raise RenderError(
                    "FFmpeg preview: " + err.read(1200).decode(errors="replace")
                )
        return gpu.name


def _publish(work: Path, dest: Path) -> None:
    try:
        _publish_config(work, dest)
    except FileExistsError as exc:
        raise Conflict(f"Preview already exists: {dest.name}") from exc


def preview(
    root: Path, story: Story, clip: str, start: int, limit: int, width: int
) -> dict:
    first = start - 1
    for shot in story.shots:
        if shot.id == clip:
            break
        first += shot.frames
    else:
        raise ValueError("Unknown shot")
    if (
        not 1 <= start <= shot.frames
        or not 1 <= limit <= 480
        or width not in (640, 1280, 1920)
    ):
        raise ValueError("Invalid preview window or width")
    if shot.movie.cycles:
        raise ValueError("Cycles shots require the Blender backend")
    count = min(limit, shot.frames - start + 1)
    capacity = sum(len(story.assets[o.asset].parts) for o in shot.objects.values())
    if len(clip) > 128:
        raise ValueError("Shot ID exceeds 128 characters")
    if capacity > 4096:
        raise ValueError("Preview exceeds 4096 parts")
    parent = directory(directory(root / "outputs") / "previews")
    dest = parent / f"{story.id}-{clip}-{start}-{count}-{width}"
    if dest.exists(follow_symlinks=False):
        raise Conflict("Preview already exists")
    with TemporaryDirectory(dir=parent) as temp:
        work = Path(temp) / "video"
        work.mkdir()
        source_hash = None
        if story.soundtrack:
            source = _read_source(root, story.soundtrack)
            source_hash = sha256(source).hexdigest()
            try:
                with wave.open(BytesIO(source), "rb") as wav:
                    if (
                        wav.getnframes()
                        != sum(s.frames for s in story.shots) * wav.getframerate() // 24
                    ):
                        raise ValueError(
                            "Soundtrack must span the exact story duration"
                        )
                    audio_window(wav, work / "sound.wav", first, count)
            except (wave.Error, EOFError) as exc:
                raise ValueError("Expected PCM WAV") from exc
        captions = subtitles(story, first, count)
        if captions:
            (work / "movie.srt").write_text("\n".join(captions), encoding="utf8")
        device = _encode(work, story, shot, start, count, width, capacity)
        (work / "source.json").write_text(
            json.dumps(_receipt(story, work / "movie.mp4", source_hash, dest.name)),
            encoding="utf8",
        )
        if dest.exists(follow_symlinks=False):
            raise Conflict("Preview already exists")
        _publish(work, dest)
    return dict(
        backend="opengl",
        renderer=device,
        path=str((dest / "movie.mp4").relative_to(root)),
        frames=count,
        fps=24,
        width=width,
        height=width * 9 // 16,
        audio=bool(story.soundtrack),
        captions=len(captions),
    )


def _receipt(story: Story, path: Path, audio: str | None, window: str) -> dict:
    with path.open("rb") as file:
        digest = file_digest(file, "sha256").hexdigest()
    return {
        "story": sha256(story.model_dump_json().encode()).hexdigest(),
        "audio": audio,
        "video": digest,
        "window": window,
    }


def assemble(root: Path, story: Story) -> dict:
    """Join verified Full HD preview windows without re-rendering."""
    outputs = directory(root / "outputs")
    parent = directory(outputs / "previews")
    dest = parent / f"{story.id}-assembled"
    if dest.exists(follow_symlinks=False):
        raise Conflict("Assembly already exists")
    audio = (
        sha256(_read_source(root, story.soundtrack)).hexdigest()
        if story.soundtrack
        else None
    )
    movies = []
    for shot in story.shots:
        for start in range(1, shot.frames + 1, 480):
            count = min(480, shot.frames - start + 1)
            folder = parent / f"{story.id}-{shot.id}-{start}-{count}-1920"
            video = folder / "movie.mp4"
            receipt = folder / "source.json"
            if folder.is_symlink() or any(
                p.is_symlink() or not p.is_file() for p in (video, receipt)
            ):
                raise RenderError(f"Missing or invalid preview: {folder.name}")
            if json.loads(receipt.read_text(encoding="utf8")) != _receipt(
                story, video, audio, folder.name
            ):
                raise RenderError(
                    f"Preview changed, render a new version: {folder.name}"
                )
            movies.append(video)
    with TemporaryDirectory(dir=parent) as temp:
        work = Path(temp) / "joined"
        work.mkdir()
        stats = concatenate(movies, work / "movie.mp4")
        frames = sum(s.frames for s in story.shots)
        if stats["frames"] != frames:
            raise RenderError("Unexpected total frame count")
        captions = subtitles(story, 0, frames)
        if captions:
            (work / "movie.srt").write_text("\n".join(captions), encoding="utf8")
        if dest.exists(follow_symlinks=False):
            raise Conflict("Assembly already exists")
        _publish(work, dest)
    return stats | dict(
        path=str((dest / "movie.mp4").relative_to(root)), captions=len(captions)
    )

"""Publish an isolated render queue atomically. Never render while staging."""

from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import wave

from ..backends.audio import _read_source
from ..core.project import ProjectManager, Conflict
from ..core.workspace import _publish_config, initialize_workspace
from ..delivery import Film
from ..production import Episode, directory, dispatch
from . import Story
from .compile import compile_take
from .subtitles import subtitles


def audio_window(source: wave.Wave_read, out: Path, start: int, count: int) -> dict:
    rate = source.getframerate()
    first = start * rate // 24
    stop = (start + count) * rate // 24
    source.setpos(first)
    pcm = source.readframes(stop - first)
    if len(pcm) != (stop - first) * source.getsampwidth() * source.getnchannels():
        raise ValueError("Truncated WAV")
    with wave.open(str(out), "wb") as w:
        w.setparams(source.getparams())
        w.writeframes(pcm)
    return dict(
        file=out.name, start_frame=1, sha256=sha256(out.read_bytes()).hexdigest()
    )


def stage(
    root: Path,
    story: Story,
    clip: str | None = None,
    frame: int = 1,
    limit: int | None = None,
) -> dict:
    length = sum(s.frames for s in story.shots)
    if clip and not any(s.id == clip and frame <= s.frames for s in story.shots):
        raise ValueError("Unknown shot or frame outside shot")
    parent = directory(directory(root / "outputs") / "stories")
    name = story.id if not clip else f"{story.id}-preview"
    destination = parent / name
    if destination.exists(follow_symlinks=False):
        raise Conflict(f"Story {name} already staged")
    entries = []
    offset = 0
    with TemporaryDirectory(dir=parent) as folder:
        work = Path(folder) / "stage"
        work.mkdir()
        initialize_workspace(work)
        manager = ProjectManager(work)
        source = None
        if story.soundtrack:
            try:
                source = wave.open(BytesIO(_read_source(root, story.soundtrack)), "rb")
            except (wave.Error, EOFError) as exc:
                raise ValueError("Expected PCM WAV") from exc
            if source.getnframes() != length * source.getframerate() // 24:
                raise ValueError("Soundtrack must span the exact story duration")
        for shot in story.shots:
            if not clip or clip == shot.id:
                for start in range(frame, shot.frames + 1, 480):
                    count = min(limit or 480, shot.frames - start + 1)
                    key = f"part{len(entries) + 1:03d}"
                    scene, anim, movie = compile_take(story, shot, start, count)
                    project = manager.create(key)
                    for kind, definition in [("scene", scene), ("animation", anim)]:
                        project = manager.add_definition(
                            key,
                            project.project_id,
                            project.revision,
                            kind,
                            definition.model_dump(mode="json"),
                        )
                    base = offset + start - 1
                    audio = (
                        [audio_window(source, work / f"{key}.wav", base, count)]
                        if source
                        else []
                    )
                    episode = Episode.model_validate(
                        dict(
                            schema_version=1,
                            id=key,
                            name=shot.id,
                            timeline=dict(
                                schema_version=1,
                                shots=[dict(clip=shot.id, count=count, movie=movie)],
                                audio=audio,
                            ),
                        )
                    )
                    dispatch(work, "episode", "add", key, None, episode)
                    job = dispatch(work, "queue", "add", key, None, None)
                    entries.append(
                        dict(
                            shot=shot.id,
                            project=key,
                            first=start,
                            story_frame=base + 1,
                            frames=count,
                            job=job["id"],
                        )
                    )
                    if clip:
                        break
            offset += shot.frames
        if source:
            source.close()
        film = Film(schema_version=1, id=name, jobs=[e["job"] for e in entries])
        frames = sum(e["frames"] for e in entries)
        captions = subtitles(story, entries[0]["story_frame"] - 1, frames)
        if captions:
            (work / "movie.srt").write_text("\n".join(captions), encoding="utf-8")
        report = dict(
            workspace=str(destination.relative_to(root)),
            segments=entries,
            frames=frames,
            fps=24,
            dialogue=len(captions),
            source_frames=length,
        )
        (work / "film.json").write_text(film.model_dump_json(indent=2))
        (work / "story.json").write_text(story.model_dump_json(exclude_none=True))
        (work / "manifest.json").write_text(json.dumps(report, indent=2))
        _publish_config(work, destination)
    return report


def render_film(root: Path, film: Film, prune: bool = False) -> dict:
    """Resume each distinct source once, retaining playback order and duplicates."""
    target = directory(directory(root / "outputs") / "films") / film.id
    if target.exists(follow_symlinks=False):
        raise Conflict("Film ID already exists")
    jobs = list(dict.fromkeys(film.jobs))
    for key in jobs:
        dispatch(root, "queue", "info", str(key), None, None)
    for key in jobs:
        result = dispatch(root, "queue", "run", str(key), None, None)
        if result["status"] != "complete":
            return {"status": result["status"], "job": result}
        if prune:
            dispatch(root, "queue", "prune", str(key), None, None)
    return dispatch(root, "film", "build", None, None, film)

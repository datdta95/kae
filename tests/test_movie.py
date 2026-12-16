import json
import subprocess
from pathlib import Path

import pytest

from kae.animation import Animation
from kae.backends import blender, video
from kae.character import Character
from kae.cli import Usage, execute, parse
from kae.render import sample
from kae.render.movie import Movie, movie_packet
from kae.scene import Scene

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def load(name):
    return json.loads((EXAMPLES / f"{name}.json").read_text())


@pytest.fixture
def cast():
    actor = Character.model_validate(load("performer"))
    return (
        Scene.model_validate(load("stage")),
        {actor.id: actor},
        Animation.model_validate(load("motion")),
        Movie.model_validate(load("trio-movie")),
    )


def test_resample(cast):
    scene, actors, clip, settings = cast
    clip.fps = 12
    clip.poses = Animation.model_validate(load("wave")).poses
    before = clip.model_dump()
    data = movie_packet(scene, actors, clip, settings)
    assert clip.model_dump() == before
    assert data["settings"]["resolution"] == [1920, 1080]
    assert data["fps"] == 24
    frames = data["frames"]
    assert len(frames) == 240
    for n in range(120):
        assert frames[2 * n] == sample(clip, n + 1) | {"number": 2 * n + 1}
        assert frames[2 * n + 1]["states"] == frames[2 * n]["states"]
    assert frames[1]["transforms"] != frames[0]["transforms"]
    assert frames[1]["poses"] != frames[0]["poses"]
    assert frames[-1]["poses"] == frames[-2]["poses"]


@pytest.mark.parametrize(
    "fps,count", [(24, 120), (25, 116), (60, 48), (6, 480), (5, None), (61, None)]
)
def test_rate(cast, fps, count):
    cast[2].fps = fps
    if count is None:
        with pytest.raises(ValueError):
            movie_packet(*cast)
    else:
        assert len(movie_packet(*cast)["frames"]) == count


def test_movie_cli(tmp_path):
    assert "project movie" in execute(parse(["capabilities"]), tmp_path)["commands"]
    assert (
        "camera"
        in execute(parse(["schema", "show", "movie"]), tmp_path)["schema"]["properties"]
    )
    with pytest.raises(Usage):
        execute(
            parse(["project", "movie", "demo", "--clip", "intro", "--frame", "1"]),
            tmp_path,
        )


@pytest.mark.parametrize("failure", [True, False])
def test_movie_publish(cast, tmp_path, monkeypatch, failure):
    data = movie_packet(*cast)
    data["frames"] = data["frames"][:1]

    def fake(cmd, **kwargs):
        (Path(cmd[-1]) / "frame-0001.png").touch()
        return subprocess.CompletedProcess(cmd, 0)

    def encode(folder, fps):
        assert fps == 24
        output = folder / "movie.mp4"
        output.write_bytes(b"video")
        if failure:
            raise blender.RenderError("failed")
        return output

    monkeypatch.setattr(blender, "which", lambda _: "/usr/bin/ffmpeg")
    monkeypatch.setattr(subprocess, "run", fake)
    monkeypatch.setattr(blender, "verify_png", lambda *args: None)
    monkeypatch.setattr(video, "encode", encode)
    if failure:
        with pytest.raises(blender.RenderError):
            blender.render(tmp_path, data)
        assert not list((tmp_path / "outputs").glob("movie-*"))
    else:
        out = tmp_path / blender.render(tmp_path, data)["path"]
        assert out.read_bytes() == b"video"
        assert list(out.parent.iterdir()) == [out]


def test_cycles_movie_is_explicit_and_keeps_queue_format(cast):
    from pydantic import ValidationError
    from kae.render.movie import MovieRequest, standalone_movie

    scene, actors, clip, studio = cast
    base = studio.model_dump()
    cycles = dict(device="auto", lights=load("preview")["lights"], samples=8)
    request = MovieRequest.model_validate(base | dict(cycles=cycles))
    actual = standalone_movie(scene, actors, clip, request, 819)
    assert actual["profile"] == "cycles_movie"
    assert (actual["device"], actual["seed"]) == ("auto", 819)
    assert actual["settings"]["resolution"] == [1920, 1080]
    assert actual["settings"]["lights"] == cycles["lights"]
    assert "studio" not in actual["settings"]
    assert standalone_movie(
        scene, actors, clip, MovieRequest.model_validate(base), 819
    ) == movie_packet(*cast)
    with pytest.raises(ValidationError):
        Movie.model_validate(base | dict(cycles=cycles))

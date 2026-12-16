"""Sample short clips at 24 fps for the Workbench studio renderer."""

from ..animation import Animation
from ..character import Character
from ..scene import Scene
from . import Cycles, Directed, RGB, objects, render_frame, check_render_budget

FPS = 24


class Movie(Directed):
    background: RGB


class MovieRequest(Movie):
    """Select Cycles per shot or keep the default Workbench profile."""

    cycles: Cycles | None = None


def movie_packet(
    scene: Scene, characters: dict[str, Character], clip: Animation, settings: Movie
) -> dict:
    clip.validate_scene(scene)
    if clip.fps > 60 or clip.duration_frames > 20 * clip.fps:
        raise ValueError("Movie input supports up to 60 fps and 20 seconds")
    # Integer ticks at source_fps * FPS preserve key times and step transitions.
    # One source interval spans FPS ticks, one output interval spans clip.fps ticks.
    ticks = range(1, clip.duration_frames * FPS + 1, clip.fps)
    check_render_budget(clip, ticks, FPS)
    timeline = clip.model_copy(deep=True)
    timeline.duration_frames *= FPS
    timeline.fps *= FPS
    for keys in (
        *(t.keyframes for t in timeline.tracks),
        *(p.keys for p in timeline.poses),
        *(s.transitions for s in timeline.state_machines),
    ):
        for key in keys:
            key.frame = 1 + (key.frame - 1) * FPS
    return {
        "objects": objects(
            scene, characters, frozenset(t.object_id for t in clip.poses)
        ),
        "settings": settings.model_dump(exclude={"camera_keys", "cycles"})
        | {
            "resolution": [1920, 1080],
            "studio": scene.studio.model_dump() if scene.studio else None,
        },
        "frames": [
            render_frame(timeline, tick, FPS)
            | {"number": index}
            | settings.camera_at(1 + (tick - 1) / FPS, clip.duration_frames)
            for index, tick in enumerate(ticks, 1)
        ],
        "fps": FPS,
        "profile": "studio",
    }


def standalone_movie(
    scene: Scene,
    characters: dict[str, Character],
    clip: Animation,
    settings: MovieRequest,
    seed: int,
) -> dict:
    result = movie_packet(scene, characters, clip, settings)
    if settings.cycles is not None:
        result.update(profile="cycles_movie", device=settings.cycles.device, seed=seed)
        result["settings"].pop("studio")
        result["settings"].update(settings.cycles.model_dump(exclude={"device"}))
    return result

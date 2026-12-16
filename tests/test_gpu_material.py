from pathlib import Path
from unittest.mock import MagicMock

import pytest

from kae.backends.blender import RenderError
from kae.backends.opengl import Renderer, renderer
from kae.story import Story
from kae.story.compile import compile_take
from kae.story.preview import batches

CAMERA = {"position": [0.0, -6.0, 0.0], "target": [0.0, 0.0, 0.0], "lens_mm": 40}
BACKGROUND = [0.1, 0.1, 0.1]
ROW = [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 1.0, 0.8, 0.35, 0.15]


def test_material_factors_survive_story_compilation() -> None:
    path = Path(__file__).parents[1] / "examples/kinetic.json"
    story = Story.model_validate_json(path.read_text())
    for index, material in enumerate(story.materials):
        material.roughness = index * 0.7
        material.metallic = 1 - index * 0.6
    scene, animation, _ = compile_take(story, story.shots[0], 1, 24)
    groups = batches(scene, animation, 1)
    materials = {material.id: material for material in story.materials}
    for part in scene.objects:
        material = materials[part.material_id]
        assert groups[part.primitive][0][9:] == [
            *material.color,
            material.roughness,
            material.metallic,
        ]


def test_unchanged_batches_and_frames_avoid_gpu_work() -> None:
    gpu = Renderer.__new__(Renderer)
    gpu.np = pytest.importorskip("numpy")
    gpu.fbo = MagicMock()
    gpu.program = MagicMock()
    gpu.instances = {"box": MagicMock(), "sphere": MagicMock()}
    gpu.meshes = {"box": MagicMock(), "sphere": MagicMock()}
    gpu._uploaded = {}
    gpu._frame_key = None
    gpu._frame = None
    data = {"box": [ROW + [0.5, 0.0]], "sphere": [ROW + [0.5, 0.0]]}
    original = gpu.draw(data, CAMERA, BACKGROUND)
    assert original is gpu.draw(data, CAMERA, BACKGROUND)
    assert gpu.fbo.read.call_count == 1
    assert gpu.meshes["sphere"].render.call_count == 1
    data["sphere"][0][0] += 0.5
    gpu.draw(data, CAMERA, BACKGROUND)
    assert gpu.fbo.read.call_count == 2
    assert gpu.instances["box"].write.call_count == 1
    assert gpu.instances["sphere"].write.call_count == 2
    gpu.draw(data, CAMERA | {"position": [1.0, -6.0, 0.0]}, BACKGROUND)
    assert gpu.fbo.read.call_count == 3
    assert gpu.instances["sphere"].write.call_count == 2


def test_surface_factors_change_rendered_pixels() -> None:
    from contextlib import ExitStack

    with ExitStack() as stack:
        try:
            gpu = stack.enter_context(renderer(256, 1))
        except RenderError as exc:
            pytest.skip(str(exc))
        smooth = gpu.draw({"sphere": [ROW + [0.05, 0.0]]}, CAMERA, BACKGROUND)
        rough = gpu.draw({"sphere": [ROW + [0.95, 0.0]]}, CAMERA, BACKGROUND)
        metal = gpu.draw({"sphere": [ROW + [0.95, 1.0]]}, CAMERA, BACKGROUND)
        assert smooth != rough
        assert rough != metal

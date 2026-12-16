from unittest.mock import patch

import pytest

from kae.backends.blender import RenderError
from kae.backends.opengl import _contacts, _matrix, renderer

_CAMERA = {"position": [2.0, -6.0, 3.0], "target": [0.0, 0.0, 0.5], "lens_mm": 38}
_BG = [0.09, 0.13, 0.19]
_SPHERE = [0.0, 0.0, 0.5, 0, 0, 0, 1, 1, 1, 0.7, 0.2, 0.1, 0.45, 0.0]
_GROUND = [0.0, 0.0, -0.1, 0, 0, 0, 6, 6, 0.2, 0.4, 0.45, 0.5, 0.6, 0.0]


def test_contact_candidates_have_stable_cap_and_exclude_floor() -> None:
    high = _SPHERE[:2] + [4.0] + _SPHERE[3:]
    copies = [[i, *_SPHERE[1:]] for i in range(20)]
    contacts = _contacts({"box": [_GROUND], "sphere": [high, *copies]})
    assert contacts == [[i, 0, 0.5, 0.48] for i in range(16)]


def test_studio_is_opt_in_and_camera_matrix_is_reused() -> None:
    try:
        with (
            renderer(160, 2) as gpu,
            patch("kae.backends.opengl._matrix", wraps=_matrix) as matrix,
        ):
            batches = {"box": [_GROUND], "sphere": [_SPHERE]}
            legacy = gpu.draw(batches, _CAMERA, _BG)
            assert gpu._msaa is None
            studio = gpu.draw(batches, _CAMERA, _BG, studio=True)
            if gpu.ctx.max_samples >= 4:
                assert gpu._msaa.samples == 4
            assert len(studio) == 160 * 90 * 3
            assert legacy != studio
            assert gpu.draw(batches, _CAMERA, _BG, studio=True) is studio
            assert gpu.draw(batches, _CAMERA, _BG) == legacy
            assert matrix.call_count == 1
            with patch("kae.backends.opengl._contacts", return_value=[]):
                changed = {**_CAMERA, "lens_mm": 39}
                unshadowed = gpu.draw(batches, changed, _BG, studio=True)
            gpu.draw(batches, _CAMERA, _BG, studio=True)
            assert gpu.draw(batches, changed, _BG, studio=True) != unshadowed
    except RenderError as exc:
        pytest.skip(str(exc))

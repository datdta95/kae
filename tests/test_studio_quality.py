from pathlib import Path
from shutil import which
import subprocess

from pydantic import ValidationError
import pytest

from kae.animation import Animation
from kae.backends import blender
from kae.render.movie import Movie, movie_packet
from kae.scene import Scene, Studio


STUDIO = {
    "light": "studio",
    "rotation_deg": 30,
    "shadow": 0.25,
    "shadow_direction": [3, 0, 4],
    "exposure": 0.5,
    "cavity": "both",
    "cavity_ridge": 0,
    "cavity_valley": 0.8,
    "anti_aliasing": 8,
}


@pytest.mark.parametrize("performance", [{}, {"performance": "fast"}])
def test_studio_serializes_legacy_settings_and_transmits_movie_quality(performance):
    legacy = {"rotation_deg": 10, "shadow": 0.2, "exposure": 1.1}
    assert Studio.model_validate(legacy).model_dump() == legacy
    authored = STUDIO | performance
    scene = Scene(
        schema_version=2, id="set", name="Set", objects=[], studio=Studio(**authored)
    )
    scene = Scene.model_validate_json(scene.model_dump_json())
    clip = Animation(
        schema_version=2, id="shot", name="Shot", scene_id="set", duration_frames=1
    )
    settings = Movie(
        camera={"position": [0, -3, 2], "target": [0, 0, 0], "lens_mm": 48},
        background=[0.4, 0.4, 0.4],
    )
    packet = movie_packet(scene, {}, clip, settings)
    assert packet["settings"]["studio"] == authored
    assert packet["settings"]["resolution"] == [1920, 1080]
    assert packet["fps"] == 24


@pytest.mark.parametrize(
    "overrides",
    [
        {"light": "custom.sl"},
        {"shadow_direction": [0, 0, 0]},
        {"shadow_direction": [0, 1]},
        {"shadow_direction": [0, 0, float("inf")]},
        {"cavity": "invalid"},
        {"cavity_ridge": -0.01},
        {"cavity_valley": 2.01},
        {"anti_aliasing": 6},
        {"anti_aliasing": 8.0},
        {"anti_aliasing": "8"},
        {"performance": "unknown"},
    ],
)
def test_studio_rejects_unavailable_or_invalid_workbench_values(overrides):
    with pytest.raises(ValidationError):
        Studio.model_validate(STUDIO | overrides)


@pytest.mark.skipif(not which("blender"), reason="Blender integration")
def test_installed_workbench_applies_opt_in_quality(tmp_path):
    driver = Path(blender.__file__).with_name("driver.py")
    script = tmp_path / "probe.py"
    studio = Studio(**STUDIO).model_dump()
    script.write_text(
        "\n".join(
            [
                "from math import isclose, radians",
                "from runpy import run_path",
                "import bpy",
                f"configure = run_path({str(driver)!r})['configure_studio']",
                "scene = bpy.context.scene",
                "scene.render.engine = 'BLENDER_WORKBENCH'",
                "display = scene.display",
                "shading = display.shading",
                "configure(scene, None)",
                "assert display.render_aa == '5'",
                "assert shading.studio_light == 'paint.sl'",
                "assert shading.show_cavity and shading.cavity_type == 'WORLD'",
                "assert isclose(shading.cavity_valley_factor, 1.35, rel_tol=1e-6)",
                f"studio = {studio!r}",
                "configure(scene, studio)",
                "assert shading.light == 'STUDIO'",
                "assert shading.studio_light == 'studio.sl'",
                "assert shading.use_world_space_lighting",
                "assert isclose(shading.studiolight_rotate_z, radians(30), rel_tol=1e-6)",
                "assert shading.show_shadows and shading.shadow_intensity == 0.25",
                "assert all(isclose(a, b, abs_tol=1e-6) for a, b in "
                "zip(display.light_direction, (0.6, 0, 0.8), strict=True))",
                "assert shading.show_cavity and shading.cavity_type == 'BOTH'",
                "assert shading.cavity_ridge_factor == shading.curvature_ridge_factor == 0",
                "assert isclose(shading.cavity_valley_factor, 0.8, rel_tol=1e-6)",
                "assert isclose(shading.curvature_valley_factor, 0.8, rel_tol=1e-6)",
                "assert scene.view_settings.exposure == 0.5",
                "assert display.render_aa == '8'",
                "configure(scene, studio | {'performance': 'fast'})",
                "assert display.render_aa == 'FXAA' and not shading.show_cavity",
                "assert shading.studio_light == 'studio.sl'",
                "assert shading.show_shadows and shading.shadow_intensity == 0.25",
                "assert scene.view_settings.exposure == 0.5",
                "configure(scene, studio | {'cavity': 'off', 'shadow': 0})",
                "assert not shading.show_cavity and not shading.show_shadows",
            ]
        ),
        encoding="utf-8",
    )
    result = subprocess.run(
        [
            "blender",
            "--background",
            "--factory-startup",
            "--disable-autoexec",
            "--offline-mode",
            "--python-exit-code",
            "1",
            "--python",
            str(script),
        ],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stdout + result.stderr

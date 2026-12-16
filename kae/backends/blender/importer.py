"""Blender-only driver for extracting static geometry from local GLB and FBX."""

from array import array
from base64 import b64decode, b64encode
from dataclasses import dataclass
import json
from math import isfinite
from pathlib import Path
import struct
import sys
from unittest.mock import patch

import bpy
from bpy_extras import image_utils

_MAX_VERTICES = 500_000
_MAX_TRIANGLES = 500_000
_MAX_TEXTURE_PIXELS = 16_777_216
_TEXTURE_APPROXIMATION = "Embedded base-color textures are sampled at triangle UV centroids into a 4-bit-per-channel sRGB palette."
_TEXTURE_FALLBACK = (
    "Unsupported, oversized or unmapped textures use the flat base color."
)
_DATA_MIME_TYPES = {
    "buffers": {"application/octet-stream", "application/gltf-buffer"},
    "images": {"image/png", "image/jpeg", "image/webp"},
}


def _check_data_uri(uri: object, field: str) -> None:
    if not isinstance(uri, str) or not uri.startswith("data:"):
        raise ValueError(f"External GLB {field} are not supported")
    header, _, payload = uri.partition(",")
    mime, marker, encoding = header[5:].partition(";")
    # Blender only treats a URI as embedded when it finds the exact
    # ";base64," delimiter. Otherwise its importer tries a filesystem path.
    if not marker or encoding != "base64" or mime not in _DATA_MIME_TYPES[field]:
        raise ValueError(f"Unsupported embedded GLB {field} data URI")
    if not payload or len(payload) % 4:
        raise ValueError(f"Invalid base64 payload in GLB {field}")
    try:
        b64decode(payload, validate=True)
        tail = payload[-4:]
        # Check the final quartet for nonzero pad bits or excess padding.
        if b64encode(b64decode(tail, validate=True)).decode("ascii") != tail:
            raise ValueError
    except ValueError as exc:
        raise ValueError(f"Invalid base64 payload in GLB {field}") from exc


def _check_glb(path: Path) -> None:
    """Refuse external data before the glTF importer can open any URI."""
    with path.open("rb") as stream:
        header = stream.read(20)
        if len(header) != 20:
            raise ValueError("Incomplete GLB header")
        magic, version, length, json_length, chunk_type = struct.unpack(
            "<4sIII4s", header
        )
        if (
            magic != b"glTF"
            or version != 2
            or length != path.stat().st_size
            or not 0 < json_length <= length - 20
            or chunk_type != b"JSON"
        ):
            raise ValueError("Expected a GLB v2 container with a JSON chunk")
        manifest = json.loads(stream.read(json_length))
    if not isinstance(manifest, dict):
        raise ValueError("Invalid GLB JSON manifest")
    for field in ("buffers", "images"):
        entries = manifest.get(field, [])
        if not isinstance(entries, list):
            raise ValueError(f"Invalid GLB {field}")
        for entry in entries:
            if not isinstance(entry, dict):
                raise ValueError(f"Invalid GLB {field} entry")
            if "uri" in entry:
                _check_data_uri(entry["uri"], field)
            elif field == "images":
                views = manifest.get("bufferViews", [])
                index = entry.get("bufferView")
                if (
                    type(index) is not int
                    or not isinstance(views, list)
                    or not 0 <= index < len(views)
                ):
                    raise ValueError("Missing image data in GLB")


def _fbx_image_placeholder(
    filepath: str, *args: object, **kwargs: object
) -> bpy.types.Image:
    """Let the bundled FBX importer pack embedded bytes without reading a path."""
    image = bpy.data.images.new(
        Path(filepath).name or "Embedded image", width=1, height=1
    )
    image.source = "FILE"
    return image


def _load(path: Path) -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1
    scene.render.fps = 24
    if path.suffix == ".glb":
        _check_glb(path)
        result = bpy.ops.import_scene.gltf(filepath=str(path), disable_bone_shape=True)
    else:
        # The bundled FBX importer calls load_image before packing its Video bytes.
        # Use a placeholder even when that path exists on the host.
        with patch.object(image_utils, "load_image", _fbx_image_placeholder):
            result = bpy.ops.import_scene.fbx(
                filepath=str(path),
                anim_offset=1,
                use_image_search=False,
                use_custom_props=False,
            )
    if result != {"FINISHED"}:
        raise ValueError(f"Blender could not import {path.suffix.upper()}")
    for image in bpy.data.images:
        if not image.packed_file or image.packed_file.size <= 0 or min(image.size) <= 0:
            raise ValueError(f"External, missing or invalid image: {image.name}")
    for obj in scene.objects:
        if obj.type == "ARMATURE":
            obj.data.pose_position = "REST"
    scene.frame_set(1)


def _srgb(value: float) -> float:
    if not isfinite(value):
        raise ValueError("Non-finite base color")
    value = max(0.0, min(1.0, value))
    if value <= 0.0031308:
        return 12.92 * value
    return min(1.0, 1.055 * value ** (1 / 2.4) - 0.055)


def _linear(value: float) -> float:
    return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4


def _base_color(
    material: bpy.types.Material | None, glb: bool, warnings: set[str]
) -> tuple[list[float], bpy.types.Node | None]:
    """Extract a constant factor and a directly connected image texture."""
    if material is None:
        return [_linear(0.8)] * 3, None
    color = material.diffuse_color
    texture = None
    if material.use_nodes and material.node_tree:
        nodes = material.node_tree.nodes
        shader = next((node for node in nodes if node.type == "BSDF_PRINCIPLED"), None)
        if shader is None and glb:
            shader = next((node for node in nodes if node.type == "EMISSION"), None)
        if shader is not None:
            base = shader.inputs[
                "Base Color" if shader.type == "BSDF_PRINCIPLED" else "Color"
            ]
            color = base.default_value
            if glb and base.is_linked:
                color = (1.0, 1.0, 1.0)
                node = base.links[0].from_node
                if node.type == "MIX" and node.label == "Color Factor":
                    # The bundled add-on multiplies this factor by the image.
                    color = node.inputs[7].default_value
                    base = node.inputs[6]
                if base.is_linked:
                    node = base.links[0].from_node
                    if node.type == "MIX" and node.label == "Mix Vertex Color":
                        base = node.inputs[6]
            if base.is_linked:
                node = base.links[0].from_node
                if node.type == "TEX_IMAGE":
                    texture = node
                elif node.type != "VERTEX_COLOR":
                    warnings.add(_TEXTURE_FALLBACK)
    return list(color[:3]), texture


@dataclass
class _Pixels:
    width: int
    height: int
    channels: int
    srgb_bytes: bool
    data: array


class _TextureCache:
    """Copy each supported Blender image buffer at most once."""

    def __init__(self) -> None:
        self.images: dict[int, _Pixels | None] = {}
        self.total_pixels = 0

    def get(self, image: bpy.types.Image) -> _Pixels | None:
        key = image.as_pointer()
        if key in self.images:
            return self.images[key]
        width, height = image.size
        size = width * height
        channels = image.channels
        space = image.colorspace_settings.name
        pixels = None
        if (
            self.total_pixels + size <= _MAX_TEXTURE_PIXELS
            and channels >= 3
            and len(image.pixels) == size * channels
            and space in {"sRGB", "Linear Rec.709", "Non-Color"}
        ):
            data = array("f", [0.0]) * (size * channels)
            image.pixels.foreach_get(data)
            pixels = _Pixels(
                width, height, channels, space == "sRGB" and not image.is_float, data
            )
            self.total_pixels += size
        self.images[key] = pixels
        return pixels


def _uv_layer(texture: bpy.types.Node, mesh: bpy.types.Mesh):
    vector = texture.inputs["Vector"]
    if not vector.is_linked:
        return mesh.uv_layers.active
    link = vector.links[0]
    if link.from_node.type == "UVMAP":
        name = link.from_node.uv_map
        return mesh.uv_layers.get(name) if name else mesh.uv_layers.active
    if link.from_node.type == "TEX_COORD" and link.from_socket.name == "UV":
        return mesh.uv_layers.active
    return None


def _wrap(value: float, extension: str) -> float | None:
    if not isfinite(value):
        raise ValueError("Non-finite texture UV coordinate")
    if extension == "REPEAT":
        return value % 1
    if extension == "MIRROR":
        return 1 - abs(value % 2 - 1)
    if extension == "CLIP" and not 0 <= value <= 1:
        return None
    return max(0.0, min(1.0, value))


def _sample_texture(
    texture, triangle, pixels: _Pixels, uv, factor: list[float]
) -> tuple[int, ...] | None:
    points = [uv.data[index].uv for index in triangle.loops]
    u = _wrap(sum(point.x for point in points) / 3, texture.extension)
    v = _wrap(sum(point.y for point in points) / 3, texture.extension)
    if u is None or v is None:
        return None
    x = min(pixels.width - 1, int(u * pixels.width))
    y = min(pixels.height - 1, int(v * pixels.height))
    offset = (y * pixels.width + x) * pixels.channels
    rgb = pixels.data[offset : offset + 3]
    linear = [_linear(value) for value in rgb] if pixels.srgb_bytes else rgb
    return tuple(
        round(15 * _srgb(value * tint))
        for value, tint in zip(linear, factor, strict=True)
    )


def _mesh_record(
    obj: bpy.types.Object,
    evaluated: bpy.types.Object,
    mesh: bpy.types.Mesh,
    glb: bool,
    textures: _TextureCache,
    warnings: set[str],
) -> dict:
    matrix = evaluated.matrix_world
    vertices = [list(matrix @ vertex.co) for vertex in mesh.vertices]
    if any(not isfinite(value) for vertex in vertices for value in vertex):
        raise ValueError(f"Non-finite vertex coordinate in mesh {obj.name!r}")
    mirrored = matrix.to_3x3().determinant() < 0
    faces = []
    materials = []
    smooth = []
    sources = [
        _base_color(slot.material, glb, warnings) for slot in evaluated.material_slots
    ]
    if not sources:
        sources = [_base_color(None, glb, warnings)]
    palette = [[_srgb(channel) for channel in color] for color, _ in sources]
    sampled_slots = {}
    sampled_palette = {}
    for index, (color, texture) in enumerate(sources):
        if texture is None:
            continue
        uv = _uv_layer(texture, mesh)
        pixels = (
            textures.get(texture.image)
            if texture.image is not None and uv is not None
            else None
        )
        if pixels is None:
            warnings.add(_TEXTURE_FALLBACK)
            continue
        sampled_slots[index] = (texture, pixels, uv, color)
    for triangle in mesh.loop_triangles:
        indices = list(triangle.vertices)
        faces.append(indices[::-1] if mirrored else indices)
        index = triangle.material_index
        if not 0 <= index < len(sources):
            raise ValueError(f"Invalid material index in mesh {obj.name!r}")
        if index in sampled_slots:
            texture, pixels, uv, color = sampled_slots[index]
            sampled = _sample_texture(texture, triangle, pixels, uv, color)
            if sampled is None:
                warnings.add(_TEXTURE_FALLBACK)
            else:
                warnings.add(_TEXTURE_APPROXIMATION)
                if sampled not in sampled_palette:
                    sampled_palette[sampled] = len(palette)
                    palette.append([channel / 15 for channel in sampled])
                index = sampled_palette[sampled]
        materials.append(index)
        smooth.append(bool(mesh.polygons[triangle.polygon_index].use_smooth))
    return {
        "name": obj.name,
        "vertices": vertices,
        "faces": faces,
        "colors": palette,
        "materials": materials,
        "smooth": smooth,
    }


def _geometry(glb: bool) -> dict:
    scene = bpy.context.scene
    depsgraph = bpy.context.evaluated_depsgraph_get()
    meshes = []
    vertices = triangles = 0
    textures = _TextureCache()
    warnings: set[str] = set()
    for obj in sorted(scene.objects, key=lambda obj: obj.name):
        if obj.type != "MESH":
            continue
        evaluated = obj.evaluated_get(depsgraph)
        mesh = evaluated.to_mesh(preserve_all_data_layers=True, depsgraph=depsgraph)
        try:
            mesh.calc_loop_triangles()
            vertices += len(mesh.vertices)
            triangles += len(mesh.loop_triangles)
            if vertices > _MAX_VERTICES or triangles > _MAX_TRIANGLES:
                raise ValueError("Asset exceeds 500,000 vertices or 500,000 triangles")
            if not mesh.loop_triangles:
                continue
            if mesh.color_attributes:
                warnings.add("Vertex colors are ignored.")
            meshes.append(_mesh_record(obj, evaluated, mesh, glb, textures, warnings))
        finally:
            evaluated.to_mesh_clear()
    if not meshes:
        raise ValueError("Asset has no triangle meshes")
    bones = sorted(
        {
            bone.name
            for obj in scene.objects
            if obj.type == "ARMATURE"
            for bone in obj.data.bones
        }
    )
    actions = sorted(action.name for action in bpy.data.actions)
    if bpy.data.images:
        warnings.add(
            "Texture pixels are omitted from stored geometry. Other texture channels are ignored."
        )
    if bones or actions:
        warnings.add(
            "Bones and actions are listed for inspection. Exported geometry is static."
        )
    return {
        "meshes": meshes,
        "bones": bones,
        "actions": actions,
        "warnings": sorted(warnings),
    }


def main(folder: Path) -> None:
    sources = [folder / name for name in ("source.glb", "source.fbx")]
    sources = [path for path in sources if path.is_symlink() or path.exists()]
    if len(sources) != 1 or sources[0].is_symlink() or not sources[0].is_file():
        raise ValueError("Expected exactly one regular source.glb or source.fbx")
    source = sources[0]
    _load(source)
    geometry = _geometry(source.suffix == ".glb")
    with (folder / "geometry.json").open("w", encoding="utf-8") as stream:
        json.dump(geometry, stream, allow_nan=False, separators=(",", ":"))


if __name__ == "__main__":
    folder = Path(sys.argv[sys.argv.index("--") + 1]).absolute()
    try:
        main(folder)
    except Exception as exc:
        (folder / "error.txt").write_text(str(exc) + "\n", encoding="utf-8")
        raise

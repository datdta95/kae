"""Export one authored kit asset as a static GLB on the CPU."""

from typing import TYPE_CHECKING

from pydantic import model_validator

from ..scene import Material
from ..scene.geometry import primitive
from ..story import Asset, Part

if TYPE_CHECKING:
    from trimesh import Trimesh


class _BuildAsset(Asset):
    materials: list[Material]

    @model_validator(mode="after")
    def validate_references(self) -> "_BuildAsset":
        material_ids = {material.id for material in self.materials}
        part_ids = {part.id for part in self.parts}
        if len(material_ids) != len(self.materials):
            raise ValueError("Duplicate material ID")
        if len(part_ids) != len(self.parts):
            raise ValueError("Duplicate part ID")
        if self.mouth is not None and self.mouth not in part_ids:
            raise ValueError(f"Unknown mouth part {self.mouth!r}")
        for part in self.parts:
            if part.material_id not in material_ids:
                raise ValueError(
                    f"Part {part.id!r}: unknown material {part.material_id!r}"
                )
        return self


def _geometry(part: Part) -> "Trimesh":
    from trimesh import Trimesh

    vertices, faces = primitive(part.primitive)
    positions = [(x, z, -y) for x, y, z in map(part.transform.apply, vertices)]
    triangles = [
        (face[0], face[index], face[index + 1])
        for face in faces
        for index in range(1, len(face) - 1)
    ]
    return Trimesh(vertices=positions, faces=triangles, process=False)


def _linear(channel: float) -> float:
    if channel <= 0.04045:
        return channel / 12.92
    return ((channel + 0.055) / 1.055) ** 2.4


def build_character(data: dict, *, union: bool = False) -> bytes:
    """Build GLB 2.0 bytes from a kit asset and its material declarations."""
    asset = _BuildAsset.model_validate(data)
    try:
        import trimesh
    except ImportError as exc:
        raise ValueError(
            "Character Builder requires Trimesh. Install kae[geometry]."
        ) from exc
    if union:
        try:
            import manifold3d  # noqa: F401
        except ImportError as exc:
            raise ValueError(
                "Character union requires Manifold. Install kae[geometry]."
            ) from exc

    colors = {
        material.id: [*map(_linear, material.color), 1.0]
        for material in asset.materials
    }
    materials = {
        material.id: trimesh.visual.material.PBRMaterial(
            name=material.id,
            metallicFactor=material.metallic,
            roughnessFactor=material.roughness,
        )
        for material in asset.materials
    }
    groups: dict[tuple[str, str], list[Trimesh]] = {}
    for part in asset.parts:
        name = part.material_id if union else part.id
        groups.setdefault((name, part.material_id), []).append(_geometry(part))

    scene = trimesh.Scene(base_frame="")
    for (name, material_id), meshes in groups.items():
        mesh = meshes[0]
        if len(meshes) > 1:
            try:
                mesh = trimesh.boolean.union(meshes, engine="manifold")
            except (ValueError, RuntimeError) as exc:
                raise ValueError(
                    f"Character union failed for material {material_id!r}: {exc}"
                ) from exc
            if mesh.is_empty:
                raise ValueError(
                    f"Character union produced no geometry for material {material_id!r}"
                )
        mesh.visual = trimesh.visual.TextureVisuals(material=materials[material_id])
        scene.add_geometry(mesh, geom_name=name, node_name=name)

    def write_base_colors(tree: dict) -> None:
        # Trimesh stores PBR colors as 8-bit values. GLB factors can keep full precision.
        for material in tree["materials"]:
            material["pbrMetallicRoughness"]["baseColorFactor"] = colors[
                material["name"]
            ]

    return trimesh.exchange.gltf.export_glb(scene, tree_postprocessor=write_base_colors)

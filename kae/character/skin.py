"""Add a per-part skeleton to a Character Builder GLB."""

import json
from math import cos, hypot, isfinite, radians, sin
from struct import Struct, pack, unpack_from
from ..scene.geometry import Transform

type Key = (
    tuple[float, float, float, float]
    | tuple[float, float, float, float, float, float, float, float, float, float]
)
type Tracks = dict[str, dict[str, list[Key]]]
_HEADER = Struct("<4sII")
_CHUNK = Struct("<I4s")


def _read(glb: bytes) -> tuple[dict, bytearray]:
    if len(glb) < 28 or _HEADER.unpack_from(glb) != (b"glTF", 2, len(glb)):
        raise ValueError("Expected a Character Builder GLB 2.0")
    json_size, kind = _CHUNK.unpack_from(glb, 12)
    end = 20 + json_size
    if kind != b"JSON" or end + 8 > len(glb):
        raise ValueError("Expected a GLB JSON chunk followed by a BIN chunk")
    binary_size, kind = _CHUNK.unpack_from(glb, end)
    if kind != b"BIN\0" or end + 8 + binary_size != len(glb):
        raise ValueError("Invalid GLB BIN chunk")
    tree = json.loads(glb[20:end])
    return tree, bytearray(glb[end + 8 :])


def _accessor(
    tree: dict,
    binary: bytearray,
    data: bytes,
    count: int,
    shape: str,
    component: int = 5126,
    target: int | None = None,
) -> int:
    binary.extend(bytes(-len(binary) % 4))
    view = dict(buffer=0, byteOffset=len(binary), byteLength=len(data))
    if target is not None:
        view["target"] = target
    index = len(tree["bufferViews"])
    tree["bufferViews"].append(view)
    binary.extend(data)
    accessors = tree["accessors"]
    accessors.append(
        dict(bufferView=index, componentType=component, count=count, type=shape)
    )
    return len(accessors) - 1


def _point(p: tuple[float, ...]) -> tuple[float, float, float]:
    x, y, z = p
    return x, z, -y


def _rotation(angles: tuple[float, ...]) -> tuple[float, ...]:
    a, b, c = (radians(value) / 2 for value in angles)
    x, y, z = sin(a), sin(b), sin(c)
    u, v, w = cos(a), cos(b), cos(c)
    # qz * qy * qx, then change basis with the same rotation as the vertices.
    return (
        *_point((x * v * w - u * y * z, u * y * w + x * v * z, u * v * z - x * y * w)),
        u * v * w + x * y * z,
    )


def _inverse_bind(x: float, y: float, z: float) -> bytes:
    return pack("<16f", 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, -x, -y, -z, 1)


def _rest_inverse(center: tuple[float, ...], angles: tuple[float, ...]) -> bytes:
    # Inverse of [R c] is [R^T -R^T c]. glTF stores matrices column first.
    rotation = Transform(rotation_deg=list(angles))
    axes = [
        _point(rotation.apply(v))
        for v in ((1.0, 0.0, 0.0), (0.0, 0.0, 1.0), (0.0, -1.0, 0.0))
    ]
    data = [value for row in zip(*axes) for value in (*row, 0.0)]
    data.extend(-sum(a * b for a, b in zip(axis, center)) for axis in axes)
    return pack("<16f", *data, 1.0)


def _keys(keys: list[Key]) -> list[Key]:
    times = []
    for key in keys:
        if len(key) not in (4, 10) or any(
            not isfinite(x) or abs(x) > 3e38 for x in key
        ):
            raise ValueError(
                "Expected a finite translation or TRS key in float32 range"
            )
        if len(key) == 10 and any(x <= 0 for x in key[7:]):
            raise ValueError("Joint scale must be positive")
        times.append(unpack_from("<f", pack("<f", key[0]))[0])
    if not times or times[0] < 0 or any(a >= b for a, b in zip(times, times[1:])):
        raise ValueError("Joint key times must increase and be nonnegative")
    return keys


def _animate(
    tree: dict,
    binary: bytearray,
    tracks: Tracks,
    joints: dict[str, tuple[int, tuple[float, ...]]],
    rest: dict[str, Transform],
) -> None:
    animations = []
    for name, clip in tracks.items():
        if not name or not clip:
            raise ValueError("Expected a named animation with at least one track")
        channels, samplers = [], []
        for part_name, values in clip.items():
            if part_name not in joints:
                raise ValueError(f"Unknown joint {part_name!r} in clip {name!r}")
            node, center = joints[part_name]
            angles = (
                tuple(rest[part_name].rotation_deg)
                if part_name in rest
                else (0.0, 0.0, 0.0)
            )
            keys = _keys(values)
            times = [key[0] for key in keys]
            timing = _accessor(
                tree, binary, pack(f"<{len(keys)}f", *times), len(keys), "SCALAR"
            )
            encoded = unpack_from(f"<{len(keys)}f", pack(f"<{len(keys)}f", *times))
            tree["accessors"][timing].update(min=[encoded[0]], max=[encoded[-1]])
            paths = {
                "translation": [
                    tuple(a + b for a, b in zip(center, _point(k[1:4]), strict=True))
                    for k in keys
                ]
            }
            if any(len(key) == 10 for key in keys):
                paths["rotation"] = []
                paths["scale"] = []
                for key in keys:
                    delta = key[4:7] if len(key) == 10 else (0.0, 0.0, 0.0)
                    rotation = _rotation(tuple(a + b for a, b in zip(angles, delta)))
                    previous = paths["rotation"]
                    if (
                        previous
                        and sum(
                            a * b for a, b in zip(previous[-1], rotation, strict=True)
                        )
                        < 0
                    ):
                        rotation = tuple(-x for x in rotation)
                    previous.append(rotation)
                    paths["scale"].append(
                        (key[7], key[9], key[8]) if len(key) == 10 else (1.0, 1.0, 1.0)
                    )
            for path, rows in paths.items():
                flat = [x for row in rows for x in row]
                output = _accessor(
                    tree,
                    binary,
                    pack(f"<{len(flat)}f", *flat),
                    len(keys),
                    f"VEC{len(rows[0])}",
                )
                channels.append(
                    dict(sampler=len(samplers), target=dict(node=node, path=path))
                )
                samplers.append(
                    dict(input=timing, output=output, interpolation="LINEAR")
                )
        animations.append(dict(name=name, channels=channels, samplers=samplers))
    if animations:
        tree["animations"] = animations


def _weights(
    tree: dict,
    binary: bytearray,
    position: dict,
    center: tuple[float, ...],
    neighbor: tuple[float, ...],
) -> bytes:
    axis = tuple(b - a for a, b in zip(center, neighbor, strict=True))
    length_squared = sum(delta * delta for delta in axis)
    if not length_squared:
        raise ValueError("Soft skin requires distinct joint centers")

    # Builder positions are little-endian float32 in the GLB buffer.
    view = tree["bufferViews"][position["bufferView"]]
    offset = view.get("byteOffset", 0) + position.get("byteOffset", 0)
    stride = view.get("byteStride", 12)
    result = bytearray()
    for i in range(position["count"]):
        vertex = unpack_from("<3f", binary, offset + i * stride)
        projected = (
            sum(
                (v - a) * delta
                for v, a, delta in zip(vertex, center, axis, strict=True)
            )
            / length_squared
        )
        weight = min(1.0, max(0.0, projected))
        result.extend(pack("<4f", 1.0 - weight, weight, 0, 0))
    return bytes(result)


def skin_glb(
    glb: bytes,
    tracks: Tracks,
    *,
    rest: dict[str, Transform] | None = None,
    soft: dict[str, str] | None = None,
) -> bytes:
    """Bind meshes to their own joints and optional soft skin neighbors."""
    rest = rest or {}
    tree, binary = _read(glb)
    nodes = tree["nodes"]
    parts = [(node, tree["meshes"][node["mesh"]]) for node in nodes if "mesh" in node]
    names = [node["name"] for node, _ in parts]
    if (
        not names
        or len(names) != len(set(names))
        or len(names) > 65535
        or "skins" in tree
    ):
        raise ValueError("Expected unique, unskinned Character Builder parts")
    soft = soft or {}
    joint_indices = {name: index for index, name in enumerate(names, 1)}
    for name, neighbor in soft.items():
        if (
            name not in joint_indices
            or neighbor not in joint_indices
            or name == neighbor
        ):
            raise ValueError(f"Invalid soft skin pair {name!r} and {neighbor!r}")
    root_name = "KAE_ROOT"
    while root_name in names:
        root_name += "_"
    root = len(nodes)
    nodes.append(dict(name=root_name, children=[]))
    tree["scenes"][tree.get("scene", 0)]["nodes"].append(root)
    joints = {}
    matrices = [_inverse_bind(0.0, 0.0, 0.0)]
    for node, mesh in parts:
        centers = []
        for prim in mesh["primitives"]:
            attrs = prim["attributes"]
            pos = tree["accessors"][attrs["POSITION"]]
            centers.extend((pos["min"], pos["max"]))
        center = tuple(
            (min(axis) + max(axis)) / 2 for axis in zip(*centers, strict=True)
        )
        if not isfinite(hypot(*center)):
            raise ValueError("Expected a finite joint center")
        part_name = node["name"]
        original = rest.get(part_name)
        if original:
            center = _point(tuple(original.position))
        joint = len(nodes)
        joints[part_name] = joint, center
        nodes[root]["children"].append(joint)
        nodes.append(dict(name=part_name, translation=list(center)))
        if original and any(original.rotation_deg):
            angles = tuple(original.rotation_deg)
            nodes[joint]["rotation"] = list(_rotation(angles))
            matrices.append(_rest_inverse(center, angles))
        else:
            matrices.append(_inverse_bind(*center))
    for node, mesh in parts:
        name = node["name"]
        neighbor = soft.get(name)
        index = joint_indices[name]
        for prim in mesh["primitives"]:
            attrs = prim["attributes"]
            position = tree["accessors"][attrs["POSITION"]]
            count = position["count"]
            weights = (
                _weights(tree, binary, position, joints[name][1], joints[neighbor][1])
                if neighbor is not None
                else pack("<4f", 1, 0, 0, 0) * count
            )
            attrs["JOINTS_0"] = _accessor(
                tree,
                binary,
                pack("<4H", index, joint_indices.get(neighbor, 0), 0, 0) * count,
                count,
                "VEC4",
                5123,
                34962,
            )
            attrs["WEIGHTS_0"] = _accessor(
                tree, binary, weights, count, "VEC4", target=34962
            )
        node.update(name="mesh/" + name, skin=0)
    tree["skins"] = [
        dict(
            skeleton=root,
            joints=[root, *(i for i, _ in joints.values())],
            inverseBindMatrices=_accessor(
                tree, binary, b"".join(matrices), len(matrices), "MAT4"
            ),
        )
    ]
    _animate(tree, binary, tracks, joints, rest)
    tree["buffers"][0]["byteLength"] = len(binary)
    payload = json.dumps(
        tree, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    ).encode()
    payload += b" " * (-len(payload) % 4)
    return b"".join(
        (
            _HEADER.pack(b"glTF", 2, 28 + len(payload) + len(binary)),
            _CHUNK.pack(len(payload), b"JSON"),
            payload,
            _CHUNK.pack(len(binary), b"BIN\0"),
            binary,
        )
    )

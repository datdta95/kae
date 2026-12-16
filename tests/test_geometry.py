from collections import Counter
from math import isclose

import pytest

from kae.scene.geometry import Transform, primitive


@pytest.mark.parametrize("kind", ["box", "sphere", "cylinder"])
def test_mesh_closed_oriented_and_deterministic(kind):
    vertices, faces = primitive(kind)
    assert (vertices, faces) == primitive(kind)
    assert len(set(vertices)) == len(vertices)
    edges = Counter((a, b) for face in faces for a, b in zip(face, face[1:] + face[:1]))
    assert all(count == 1 and edges[b, a] == 1 for (a, b), count in edges.items())
    assert len(vertices) - len(edges) // 2 + len(faces) == 2
    for face in faces:
        a, b, c = [vertices[i] for i in face[:3]]
        u = [x - y for x, y in zip(b, a)]
        v = [x - y for x, y in zip(c, a)]
        normal = [u[i - 2] * v[i - 1] - v[i - 2] * u[i - 1] for i in range(3)]
        assert sum(x * y for x, y in zip(a, normal)) > 0
    for axis in zip(*vertices):
        assert isclose(min(axis), -0.5) and isclose(max(axis), 0.5)


@pytest.mark.parametrize(
    "angles,point,expected",
    [
        ([90, 0, 0], (0, 1, 0), (1, 2, 4)),
        ([0, 90, 0], (0, 0, 1), (2, 2, 3)),
        ([0, 0, 90], (1, 0, 0), (1, 4, 3)),
        ([90, 90, 0], (0, 1, 0), (2, 2, 3)),
    ],
)
def test_transform_order(angles, point, expected):
    transform = Transform(position=[1, 2, 3], rotation_deg=angles, scale=[2, 1, 1])
    assert transform.apply(point) == pytest.approx(expected)


@pytest.mark.parametrize(
    "data",
    [
        {"position": [1, 2]},
        {"scale": [1, 0, 1]},
        {"rotation_deg": [0, 0, float("nan")]},
        {"scale": [1, True, 1]},
    ],
)
def test_invalid_transform(data):
    with pytest.raises(ValueError):
        Transform(**data)

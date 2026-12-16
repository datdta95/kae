"""Deterministic inverse kinematics for two fixed-length segments."""

from math import hypot, isfinite, sqrt

from ..scene.geometry import Point


def _difference(a: Point, b: Point) -> Point:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _add_scaled(origin: Point, direction: Point, distance: float) -> Point:
    return (
        origin[0] + direction[0] * distance,
        origin[1] + direction[1] * distance,
        origin[2] + direction[2] * distance,
    )


def _divide(vector: Point, length: float) -> Point:
    return (vector[0] / length, vector[1] / length, vector[2] / length)


def _cross(a: Point, b: Point) -> Point:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _bend_direction(axis: Point, pole_direction: Point) -> Point:
    normal = _cross(axis, pole_direction)
    if hypot(*normal) <= 1e-12:
        # The least aligned cardinal axis gives a deterministic bend plane.
        basis = min(
            ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)),
            key=lambda direction: abs(sum(a * b for a, b in zip(axis, direction))),
        )
        normal = _cross(axis, basis)
    perpendicular = _cross(normal, axis)
    return _divide(perpendicular, hypot(*perpendicular))


def solve_two_bone(
    root: Point, target: Point, pole: Point, upper: float, lower: float
) -> tuple[Point, Point]:
    """Return the knee and tip, preserving segment lengths within float precision.

    All points share one Cartesian coordinate system. The pole is a point that
    indicates the preferred knee side. Targets outside the reach interval are
    clamped to its closest boundary along the root-to-target axis.
    """
    if not all(map(isfinite, (*root, *target, *pole, upper, lower))):
        raise ValueError("IK inputs must be finite")
    if upper <= 0 or lower <= 0:
        raise ValueError("IK segment lengths must be positive")

    toward_target = _difference(target, root)
    toward_pole = _difference(pole, root)
    distance, pole_distance = hypot(*toward_target), hypot(*toward_pole)
    inner, outer = abs(upper - lower), upper + lower
    if not all(map(isfinite, (distance, pole_distance, outer))) or not all(
        isfinite(abs(value) + outer) for value in root
    ):
        raise ValueError("IK distances exceed the floating-point range")

    pole_direction = (
        _divide(toward_pole, pole_distance) if pole_distance else (1.0, 0.0, 0.0)
    )
    if not distance and upper == lower:
        return _add_scaled(root, pole_direction, upper), root

    axis = _divide(toward_target, distance) if distance else pole_direction
    if distance >= outer:
        return _add_scaled(root, axis, upper), _add_scaled(root, axis, outer)
    if distance <= inner:
        offset = upper if upper >= lower else -upper
        return _add_scaled(root, axis, offset), _add_scaled(root, axis, inner)

    # Split the triangle into axial and perpendicular components. Factoring the
    # difference of squares also handles equal lengths near a fully folded pose.
    along = 0.5 * distance + 0.5 * ((upper - lower) / distance) * outer
    cosine = max(-1.0, min(1.0, along / upper))
    height = upper * sqrt((1.0 - cosine) * (1.0 + cosine))
    center = _add_scaled(root, axis, upper * cosine)
    return _add_scaled(center, _bend_direction(axis, pole_direction), height), target

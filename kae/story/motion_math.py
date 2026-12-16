"""Deterministic horizontal routing and vertical bounce trajectories."""

from heapq import heappop, heappush
from math import dist, expm1, floor, fmod, isfinite, log, log1p, sqrt

Point = tuple[float, float]
Rectangle = tuple[float, float, float, float]


def _inside(point: Point, box: Rectangle) -> bool:
    x, y = point
    left, bottom, right, top = box
    return left < x < right and bottom < y < top


def _crosses(start: Point, end: Point, box: Rectangle) -> bool:
    """Test intersection with the open interior, allowing a grazing path."""
    enter, leave = 0.0, 1.0
    for a, b, low, high in zip(start, end, box[:2], box[2:]):
        change = b - a
        if not change:
            if not low < a < high:
                return False
            continue
        first, last = sorted(((low - a) / change, (high - a) / change))
        enter, leave = max(enter, first), min(leave, last)
        if enter >= leave:
            return False
    return enter < leave


def route(
    start: Point, end: Point, obstacles: list[Rectangle], radius: float
) -> list[Point]:
    """Find a shortest polyline in XY outside expanded obstacle interiors."""
    if not all(isfinite(value) for value in (*start, *end, radius)) or radius < 0:
        raise ValueError("Route requires finite endpoints and a nonnegative radius")
    boxes = []
    for left, bottom, right, top in obstacles:
        box = left - radius, bottom - radius, right + radius, top + radius
        if not all(map(isfinite, box)) or left >= right or bottom >= top:
            raise ValueError("Route obstacles require finite, ordered bounds")
        if _inside(start, box) or _inside(end, box):
            raise ValueError("Route endpoint is inside an expanded obstacle")
        boxes.append(box)

    if not any(_crosses(start, end, box) for box in boxes):
        return [start, end]

    corners = {
        (x, y)
        for left, bottom, right, top in boxes
        for x in (left, right)
        for y in (bottom, top)
    }
    vertices = [
        start,
        end,
        *(
            point
            for point in sorted(corners - {start, end})
            if not any(_inside(point, box) for box in boxes)
        ),
    ]
    best = {0: 0.0}
    previous = {}
    queue = [(0.0, 0)]
    while queue:
        cost, node = heappop(queue)
        if cost != best[node]:
            continue
        if node == 1:
            path = [end]
            while node:
                node = previous[node]
                path.append(vertices[node])
            return path[::-1]
        for next_node, point in enumerate(vertices):
            candidate = cost + dist(vertices[node], point)
            if candidate >= best.get(next_node, float("inf")):
                continue
            if any(_crosses(vertices[node], point, box) for box in boxes):
                continue
            best[next_node] = candidate
            previous[next_node] = node
            heappush(queue, (candidate, next_node))
    raise ValueError("No route around the expanded obstacles")


def fall(
    height: float,
    seconds: float,
    restitution: float = 0.0,
    gravity: float = 9.81,
) -> float:
    """Height above a fixed floor after a drop from rest."""
    if (
        not all(map(isfinite, (height, seconds, restitution, gravity)))
        or height < 0
        or seconds < 0
        or not 0 <= restitution <= 1
        or gravity <= 0
    ):
        raise ValueError(
            "Fall requires finite, nonnegative values and positive gravity"
        )
    if not height or not seconds:
        return height
    first_impact = sqrt(height) * sqrt(2) / sqrt(gravity)
    phase = seconds / first_impact
    if phase <= 1:
        return max(0.0, height * (1 - phase) * (1 + phase))
    if not restitution:
        return 0.0
    since_impact = phase - 1
    if restitution == 1:
        if isfinite(since_impact):
            progress = (since_impact % 2) / 2
        else:
            cycles = fmod(seconds, 2 * first_impact) / first_impact
            progress = ((cycles - 1) % 2) / 2
        return height * (4 * progress * (1 - progress))

    # Successive bounce durations form a geometric series. Invert its
    # cumulative sum to sample directly, even after many impacts.
    ratio_log = log(restitution)
    first_duration = 2 * restitution
    fraction = since_impact * (1 - restitution) / first_duration
    if fraction >= 1:
        return 0.0
    completed = floor(log1p(-fraction) / ratio_log)
    decay = restitution**completed
    elapsed = first_duration * -expm1(completed * ratio_log) / (1 - restitution)
    progress = min(1.0, max(0.0, (since_impact - elapsed) / (first_duration * decay)))
    peak = height * restitution**2 * decay**2
    return peak * (4 * progress * (1 - progress))

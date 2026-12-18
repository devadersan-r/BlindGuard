"""Pure 2D geometric primitives for ground-plane occlusion and blind-zone analysis."""

from __future__ import annotations

import math
from collections.abc import Sequence

Point2D = tuple[float, float]


def _cross(o: Point2D, a: Point2D, b: Point2D) -> float:
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def _on_segment(a: Point2D, b: Point2D, p: Point2D, eps: float = 1e-9) -> bool:
    return (
        min(a[0], b[0]) - eps <= p[0] <= max(a[0], b[0]) + eps
        and min(a[1], b[1]) - eps <= p[1] <= max(a[1], b[1]) + eps
    )


def segments_intersect(a1: Point2D, a2: Point2D, b1: Point2D, b2: Point2D, eps: float = 1e-9) -> bool:
    """Return True if closed line segments [a1, a2] and [b1, b2] intersect."""
    d1 = _cross(b1, b2, a1)
    d2 = _cross(b1, b2, a2)
    d3 = _cross(a1, a2, b1)
    d4 = _cross(a1, a2, b2)

    if ((d1 > eps and d2 < -eps) or (d1 < -eps and d2 > eps)) and (
        (d3 > eps and d4 < -eps) or (d3 < -eps and d4 > eps)
    ):
        return True

    if abs(d1) <= eps and _on_segment(b1, b2, a1, eps):
        return True
    if abs(d2) <= eps and _on_segment(b1, b2, a2, eps):
        return True
    if abs(d3) <= eps and _on_segment(a1, a2, b1, eps):
        return True
    if abs(d4) <= eps and _on_segment(a1, a2, b2, eps):
        return True
    return False


def point_in_polygon(pt: Point2D, polygon: Sequence[Point2D], eps: float = 1e-9) -> bool:
    """Ray-casting point-in-polygon test treating boundary points as inside."""
    n = len(polygon)
    if n < 3:
        return False

    x, y = pt
    inside = False
    for i in range(n):
        a = polygon[i]
        b = polygon[(i + 1) % n]
        # Check exact boundary
        if abs(_cross(a, b, pt)) <= eps and _on_segment(a, b, pt, eps):
            return True
        if (a[1] > y) != (b[1] > y):
            x_int = (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) + a[0]
            if x < x_int:
                inside = not inside
    return inside


def segment_intersects_polygon(a: Point2D, b: Point2D, polygon: Sequence[Point2D]) -> bool:
    """Return True if segment [a, b] crosses or lies inside the given 2D polygon."""
    if len(polygon) < 3:
        return False
    if point_in_polygon(a, polygon) or point_in_polygon(b, polygon):
        return True
    n = len(polygon)
    for i in range(n):
        if segments_intersect(a, b, polygon[i], polygon[(i + 1) % n]):
            return True
    return False


def segment_polygon_intersection_point(
    a: Point2D,
    b: Point2D,
    polygon: Sequence[Point2D],
    eps: float = 1e-9,
) -> Point2D | None:
    """Return the closest intersection point along segment [a -> b] with polygon edges."""
    if len(polygon) < 3:
        return None
    dx1, dy1 = b[0] - a[0], b[1] - a[1]
    best_t: float | None = None
    best_pt: Point2D | None = None
    n = len(polygon)
    for i in range(n):
        c = polygon[i]
        d = polygon[(i + 1) % n]
        dx2, dy2 = d[0] - c[0], d[1] - c[1]
        denom = dx1 * dy2 - dy1 * dx2
        if abs(denom) <= eps:
            continue
        t = ((c[0] - a[0]) * dy2 - (c[1] - a[1]) * dx2) / denom
        u = ((c[0] - a[0]) * dy1 - (c[1] - a[1]) * dx1) / denom
        if -eps <= t <= 1.0 + eps and -eps <= u <= 1.0 + eps:
            t_clamped = max(0.0, min(1.0, t))
            if best_t is None or t_clamped < best_t:
                best_t = t_clamped
                best_pt = (a[0] + t_clamped * dx1, a[1] + t_clamped * dy1)
    return best_pt


def polygon_area(polygon: Sequence[Point2D]) -> float:
    """Return unsigned area of a simple 2D polygon via shoelace formula."""
    n = len(polygon)
    if n < 3:
        return 0.0
    total = 0.0
    for i in range(n):
        x1, y1 = polygon[i]
        x2, y2 = polygon[(i + 1) % n]
        total += x1 * y2 - x2 * y1
    return abs(total) * 0.5


def compute_shadow_polygon(
    observer: Point2D,
    occluder: Sequence[Point2D],
    cast_distance: float = 18.0,
) -> list[Point2D] | None:
    """Compute the 2D geometric shadow wedge cast behind occluder from observer's viewpoint.

    Projects rays from observer through the two extreme angular tangent vertices of the
    occluder polygon out by cast_distance. Returns None if observer lies inside occluder
    or polygon is degenerate.
    """
    if len(occluder) < 3 or point_in_polygon(observer, occluder):
        return None

    ox, oy = observer
    # Compute unwrapped angles relative to observer->centroid direction
    cx = sum(p[0] for p in occluder) / len(occluder)
    cy = sum(p[1] for p in occluder) / len(occluder)
    base_angle = math.atan2(cy - oy, cx - ox)

    rel_angles: list[tuple[float, Point2D, float]] = []
    for vx, vy in occluder:
        dx, dy = vx - ox, vy - oy
        dist = math.hypot(dx, dy)
        if dist < 1e-6:
            return None
        ang = math.atan2(dy, dx) - base_angle
        # Wrap to (-pi, pi]
        while ang <= -math.pi:
            ang += 2.0 * math.pi
        while ang > math.pi:
            ang -= 2.0 * math.pi
        rel_angles.append((ang, (vx, vy), dist))

    min_entry = min(rel_angles, key=lambda item: item[0])
    max_entry = max(rel_angles, key=lambda item: item[0])

    # Avoid degenerate full-surround angle
    if (max_entry[0] - min_entry[0]) >= math.pi * 0.99:
        return None

    def _project(pt: Point2D, dist: float) -> Point2D:
        ux = (pt[0] - ox) / dist
        uy = (pt[1] - oy) / dist
        return (pt[0] + ux * cast_distance, pt[1] + uy * cast_distance)

    p_min = min_entry[1]
    p_max = max_entry[1]
    far_min = _project(p_min, min_entry[2])
    far_max = _project(p_max, max_entry[2])

    return [p_min, far_min, far_max, p_max]

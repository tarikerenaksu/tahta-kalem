"""Clean geometric freehand shape recognizer for TahtaKalem (MIT).

Converts rough hand-drawn lines, circles, ellipses, rectangles, and triangles
into crisp geometric strokes while leaving handwriting and arbitrary curves untouched.
"""

from __future__ import annotations

import math
from typing import List, Optional, Sequence, Tuple

from .constants import PenStyle
from .models import (
    Point2D,
    Stroke,
    _rdp_simplify,
    make_ellipse_stroke,
    make_line_stroke,
    make_rectangle_stroke,
)


def _path_length(pts: Sequence[Point2D]) -> float:
    return sum(math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]) for i in range(1, len(pts)))


def _point_to_segment_dist(p: Point2D, a: Point2D, b: Point2D) -> float:
    dx, dy = b[0] - a[0], b[1] - a[1]
    seg_sq = dx * dx + dy * dy
    if seg_sq < 1e-9:
        return math.hypot(p[0] - a[0], p[1] - a[1])
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / seg_sq))
    proj_x = a[0] + t * dx
    proj_y = a[1] + t * dy
    return math.hypot(p[0] - proj_x, p[1] - proj_y)


def _polygon_area(pts: Sequence[Point2D]) -> float:
    n = len(pts)
    if n < 3:
        return 0.0
    acc = 0.0
    for i in range(n):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % n]
        acc += x0 * y1 - x1 * y0
    return abs(acc) * 0.5


def recognize_shape(
    points: Sequence[Point2D],
    color: Tuple[int, int, int, int],
    stroke_width: float,
) -> Optional[Stroke]:
    """Recognize a clean geometric shape from raw hand-drawn points.

    Returns a snapped Stroke (line, circle/ellipse, rectangle, or triangle) if
    the input matches with high confidence, otherwise returns None.
    """
    if len(points) < 6:
        return None

    total_len = _path_length(points)
    if total_len < 45.0:
        return None

    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    bw = max_x - min_x
    bh = max_y - min_y
    diag = math.hypot(bw, bh)
    if diag < 35.0:
        return None

    shape_sz = max(1, int(round(stroke_width)))
    p_start, p_end = points[0], points[-1]
    end_gap = math.hypot(p_end[0] - p_start[0], p_end[1] - p_start[1])

    # 1. Straight line check (open stroke with very low deviation from chord)
    if end_gap > max(40.0, total_len * 0.88):
        max_dev = max(_point_to_segment_dist(p, p_start, p_end) for p in points)
        if max_dev <= max(6.0, end_gap * 0.055):
            # Snap nearly-horizontal or nearly-vertical lines cleanly
            dx = abs(p_end[0] - p_start[0])
            dy = abs(p_end[1] - p_start[1])
            q_end = p_end
            if dy < dx * 0.06:
                q_end = (p_end[0], p_start[1])
            elif dx < dy * 0.06:
                q_end = (p_start[0], p_end[1])
            return make_line_stroke(p_start, q_end, color, shape_sz)

    # 2. Closed-shape checks (circle/ellipse, triangle, rectangle)
    is_closed = end_gap <= max(48.0, total_len * 0.24) and bw >= 24.0 and bh >= 24.0
    if not is_closed:
        return None

    cx = (min_x + max_x) * 0.5
    cy = (min_y + max_y) * 0.5
    rx = max(1.0, bw * 0.5)
    ry = max(1.0, bh * 0.5)

    # 2a. Ellipse / Circle test: normalized radial error relative to bounding ellipse
    norm_radii = [math.hypot((p[0] - cx) / rx, (p[1] - cy) / ry) for p in points]
    mean_r = sum(norm_radii) / len(norm_radii)
    err_r = sum(abs(r - 1.0) for r in norm_radii) / len(norm_radii)

    # 2b. Simplify closed contour for polygon vertex count (triangle vs rectangle)
    closed_pts = list(points) + [points[0]]
    simp = _rdp_simplify(closed_pts, epsilon=max(10.0, diag * 0.085))
    # Drop duplicate closing vertex
    if len(simp) >= 2 and math.hypot(simp[0][0] - simp[-1][0], simp[0][1] - simp[-1][1]) < max(18.0, diag * 0.14):
        verts = simp[:-1]
    else:
        verts = simp

    # Merge any near-collinear start/end corner
    if len(verts) == 4:
        # Check if 4 vertices form a good rectangle vs ellipse
        rect_area = bw * bh
        poly_area = _polygon_area(verts)
        area_ratio = poly_area / max(1.0, rect_area)
        # Measure corner sharpness: rectangle points sit close to bounding box edges
        edge_err = sum(
            min(abs(p[0] - min_x), abs(p[0] - max_x), abs(p[1] - min_y), abs(p[1] - max_y))
            for p in points
        ) / len(points)
        if area_ratio >= 0.72 and edge_err <= diag * 0.075 and err_r > 0.085:
            return make_rectangle_stroke((min_x, min_y), (max_x, max_y), color, shape_sz)

    if len(verts) == 3:
        tri_area = _polygon_area(verts)
        if tri_area >= (bw * bh) * 0.25 and err_r > 0.11:
            tri_pts = [verts[0], verts[1], verts[2], verts[0]]
            return Stroke(
                points=tri_pts,
                color=color,
                width=float(shape_sz),
                height=float(shape_sz),
                pen_style=PenStyle.MARKER,
                fit_to_curve=False,
                tip_shape="ellipse",
            )

    # Final Ellipse / Circle snap (snap nearly circular aspect ratio to exact circle)
    if 0.84 <= mean_r <= 1.16 and err_r <= 0.135:
        aspect = bw / max(1.0, bh)
        if 0.85 <= aspect <= 1.18:
            rad = (rx + ry) * 0.5
            return make_ellipse_stroke((cx, cy), (cx + rad, cy + rad), color, shape_sz)
        return make_ellipse_stroke((cx, cy), (cx + rx, cy + ry), color, shape_sz)

    return None

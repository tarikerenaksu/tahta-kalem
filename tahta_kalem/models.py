"""Core drawing models, geometric shape generators, rotated-rectangle eraser,
curve smoothing, and multi-layer Undo/Redo document engine for TahtaKalem.
"""

from __future__ import annotations

import copy
import math
from dataclasses import dataclass, field
from typing import List, Optional, Sequence, Tuple

from .constants import (
    ARROW_PARAMS_BY_SHAPE_SIZE,
    DASH_LENGTH_BY_SHAPE_SIZE,
    ERASER_ANGLE_DEG,
    PenStyle,
)

DEG_TO_RAD = 0.017453292519943295
Point2D = Tuple[float, float]
ColorARGB = Tuple[int, int, int, int]
RectTuple = Tuple[float, float, float, float]  # (x, y, w, h)


@dataclass
class Stroke:
    """A single ink or geometric shape stroke."""

    points: List[Point2D]
    color: ColorARGB
    width: float
    height: float
    pen_style: PenStyle = PenStyle.MARKER
    is_highlighter: bool = False
    fit_to_curve: bool = True
    tip_shape: str = "ellipse"  # "ellipse" or "rectangle"
    rotation_deg: float = 0.0   # 45.0 for Stylograph, 0.0 otherwise

    def clone(self) -> "Stroke":
        return Stroke(
            points=list(self.points),
            color=self.color,
            width=self.width,
            height=self.height,
            pen_style=self.pen_style,
            is_highlighter=self.is_highlighter,
            fit_to_curve=self.fit_to_curve,
            tip_shape=self.tip_shape,
            rotation_deg=self.rotation_deg,
        )


@dataclass
class LibraryItem:
    """An image placed onto gridLibraryBack."""

    image_path: str
    x: float
    y: float
    width: float
    height: float
    scale_ratio: float = 1.0
    rotation_angle: float = 0.0
    visible: bool = True
    removed_image_index: int = -1  # index of previous item hidden when re-selected, -1 if none


@dataclass
class BackgroundItem:
    """A background paper image stacked in gridBackgroundPaper."""

    image_path: str
    visible: bool = True


@dataclass
class UndoFlags:
    """Undo frame layer state flags."""

    stroke: bool = False
    stroke_collection: bool = False
    curtain_added: bool = False
    curtain_removed: bool = False
    library_item_added: bool = False
    library_collapsed: bool = False
    background_paper_added: bool = False
    background_collapsed: bool = False


# ---------------------------------------------------------------------------
# Automatic Curve Smoothing (Interactive canvas DrawingAttributes.FitToCurve=True)
# ---------------------------------------------------------------------------

def _rdp_simplify(points: Sequence[Point2D], epsilon: float) -> List[Point2D]:
    """Ramer-Douglas-Peucker simplification to remove hand tremor & pixel jitter."""
    if len(points) <= 2:
        return list(points)
    x0, y0 = points[0]
    x1, y1 = points[-1]
    dx = x1 - x0
    dy = y1 - y0
    seg_len = math.hypot(dx, dy)

    max_dist = -1.0
    max_idx = 0
    for i in range(1, len(points) - 1):
        px, py = points[i]
        if seg_len < 1e-9:
            dist = math.hypot(px - x0, py - y0)
        else:
            dist = abs(dy * px - dx * py + x1 * y0 - y1 * x0) / seg_len
        if dist > max_dist:
            max_dist = dist
            max_idx = i

    if max_dist > epsilon:
        left = _rdp_simplify(points[: max_idx + 1], epsilon)
        right = _rdp_simplify(points[max_idx:], epsilon)
        return left[:-1] + right
    return [points[0], points[-1]]


def fit_stroke_to_curve(points: Sequence[Point2D], epsilon: float = 2.2, subdivisions: int = 6) -> List[Point2D]:
    """Smooth freehand stroke via RDP jitter removal + Catmull-Rom cubic spline fitting.

    Produces the exact smooth curve-correction feel of Interactive canvas FitToCurve=True.
    """
    if len(points) <= 2:
        return list(points)

    # 1. Remove hand tremor and redundant micro-steps
    simplified = _rdp_simplify(points, epsilon)
    if len(simplified) <= 2:
        # Preserve start->end straight segment cleanly
        return simplified

    # 2. Gentle Laplacian smoothing on interior control points (preserves endpoints)
    ctrl = list(simplified)
    for _ in range(2):
        nxt = [ctrl[0]]
        for i in range(1, len(ctrl) - 1):
            nx = 0.18 * ctrl[i - 1][0] + 0.64 * ctrl[i][0] + 0.18 * ctrl[i + 1][0]
            ny = 0.18 * ctrl[i - 1][1] + 0.64 * ctrl[i][1] + 0.18 * ctrl[i + 1][1]
            nxt.append((nx, ny))
        nxt.append(ctrl[-1])
        ctrl = nxt

    # 3. Centripetal Catmull-Rom spline resampling
    n = len(ctrl)
    out: List[Point2D] = [ctrl[0]]
    for i in range(n - 1):
        p0 = ctrl[i - 1] if i > 0 else ctrl[0]
        p1 = ctrl[i]
        p2 = ctrl[i + 1]
        p3 = ctrl[i + 2] if i + 2 < n else ctrl[-1]
        for step in range(1, subdivisions + 1):
            t = step / float(subdivisions)
            t2 = t * t
            t3 = t2 * t
            x = 0.5 * (
                (2.0 * p1[0])
                + (-p0[0] + p2[0]) * t
                + (2.0 * p0[0] - 5.0 * p1[0] + 4.0 * p2[0] - p3[0]) * t2
                + (-p0[0] + 3.0 * p1[0] - 3.0 * p2[0] + p3[0]) * t3
            )
            y = 0.5 * (
                (2.0 * p1[1])
                + (-p0[1] + p2[1]) * t
                + (2.0 * p0[1] - 5.0 * p1[1] + 4.0 * p2[1] - p3[1]) * t2
                + (-p0[1] + 3.0 * p1[1] - 3.0 * p2[1] + p3[1]) * t3
            )
            out.append((x, y))
    out[-1] = points[-1]
    return out


# ---------------------------------------------------------------------------
# Exact Shape Generators (matching motion DrawLine / DrawDashLine / DrawArrow /
# DrawRectangle / DrawEllipse / DrawTriangle)
# ---------------------------------------------------------------------------

def make_line_stroke(p1: Point2D, p2: Point2D, color: ColorARGB, shape_size: int) -> Stroke:
    return Stroke(
        points=[p1, p2],
        color=color,
        width=float(shape_size),
        height=float(shape_size),
        pen_style=PenStyle.MARKER,
        is_highlighter=False,
        fit_to_curve=False,
        tip_shape="ellipse",
        rotation_deg=0.0,
    )


def make_dash_line_strokes(p1: Point2D, p2: Point2D, color: ColorARGB, shape_size: int) -> List[Stroke]:
    d = DASH_LENGTH_BY_SHAPE_SIZE.get(shape_size, 15)
    if d <= 0:
        return []
    dx = p2[0] - p1[0]
    dy = p1[1] - p2[1]
    if abs(dx) < 1e-9:
        angle_deg = 90 if dy >= 0 else -90
    else:
        angle_deg = round(math.atan(dy / dx) / DEG_TO_RAD)
    dist = round(math.hypot(p2[0] - p1[0], p2[1] - p1[1]))
    count = round(dist / float(d) / 2.0)
    rad = angle_deg * DEG_TO_RAD
    cos_a = math.cos(rad)
    sin_a = math.sin(rad)

    strokes: List[Stroke] = []
    j = 0
    for _ in range(max(0, count)):
        if p2[0] >= p1[0]:
            x1 = float(round(d * j * cos_a + p1[0]))
            y1 = float(round((-d) * j * sin_a + p1[1]))
            j += 1
            x2 = float(round(d * j * cos_a + p1[0]))
            y2 = float(round((-d) * j * sin_a + p1[1]))
            j += 1
        else:
            x1 = float(round((-d) * j * cos_a + p1[0]))
            y1 = float(round(d * j * sin_a + p1[1]))
            j += 1
            x2 = float(round((-d) * j * cos_a + p1[0]))
            y2 = float(round(d * j * sin_a + p1[1]))
            j += 1
        strokes.append(
            Stroke(
                points=[(x1, y1), (x2, y2)],
                color=color,
                width=float(shape_size),
                height=float(shape_size),
                pen_style=PenStyle.MARKER,
                is_highlighter=False,
                fit_to_curve=False,
                tip_shape="ellipse",
                rotation_deg=0.0,
            )
        )
    return strokes


def make_arrow_stroke(p1: Point2D, p2: Point2D, color: ColorARGB, shape_size: int) -> Stroke:
    angle_offset, barb_len = ARROW_PARAMS_BY_SHAPE_SIZE.get(shape_size, (24.0, 20.0))
    dx = p2[0] - p1[0]
    dy = p2[1] - p1[1]
    if abs(dx) < 1e-9:
        angle_deg = 90 if dy >= 0 else -90
    else:
        angle_deg = round(math.atan(dy / dx) / DEG_TO_RAD)

    a1 = (angle_offset - angle_deg) * DEG_TO_RAD
    a2 = (angle_offset + angle_deg) * DEG_TO_RAD

    if p2[0] < p1[0]:
        b1 = (float(round(p2[0] + barb_len * math.cos(a1))), float(round(p2[1] - barb_len * math.sin(a1))))
        b2 = (float(round(p2[0] + barb_len * math.cos(a2))), float(round(p2[1] + barb_len * math.sin(a2))))
    else:
        b1 = (float(round(p2[0] - barb_len * math.cos(a1))), float(round(p2[1] + barb_len * math.sin(a1))))
        b2 = (float(round(p2[0] - barb_len * math.cos(a2))), float(round(p2[1] - barb_len * math.sin(a2))))

    return Stroke(
        points=[p1, p2, b1, p2, b2, p2],
        color=color,
        width=float(shape_size),
        height=float(shape_size),
        pen_style=PenStyle.MARKER,
        is_highlighter=False,
        fit_to_curve=False,
        tip_shape="ellipse",
        rotation_deg=0.0,
    )


def make_rectangle_stroke(p1: Point2D, p2: Point2D, color: ColorARGB, shape_size: int) -> Stroke:
    return Stroke(
        points=[
            (p1[0], p1[1]),
            (p2[0], p1[1]),
            (p2[0], p2[1]),
            (p1[0], p2[1]),
            (p1[0], p1[1]),
        ],
        color=color,
        width=float(shape_size),
        height=float(shape_size),
        pen_style=PenStyle.MARKER,
        is_highlighter=False,
        fit_to_curve=False,
        tip_shape="rectangle",
        rotation_deg=0.0,
    )


def make_ellipse_stroke(p1: Point2D, p2: Point2D, color: ColorARGB, shape_size: int) -> Stroke:
    # Exact motion formula: center=p1, rx=p2.x-p1.x, ry=p2.y-p1.y, N=64
    cx = p1[0] - 1.0
    cy = p1[1] - 1.0
    rx = p2[0] - p1[0]
    ry = p2[1] - p1[1]
    pts: List[Point2D] = []
    for i in range(65):
        theta = (i / 64.0) * (2.0 * math.pi)
        x = cx + rx * math.sin(theta) + 0.99
        y = cy - ry * math.cos(theta) + 0.99
        pts.append((float(round(x)), float(round(y))))
    return Stroke(
        points=pts,
        color=color,
        width=float(shape_size),
        height=float(shape_size),
        pen_style=PenStyle.MARKER,
        is_highlighter=False,
        fit_to_curve=True,
        tip_shape="ellipse",
        rotation_deg=0.0,
    )


def make_triangle_step1_stroke(p1: Point2D, p2: Point2D, color: ColorARGB, shape_size: int) -> Stroke:
    return Stroke(
        points=[p1, p2],
        color=color,
        width=float(shape_size),
        height=float(shape_size),
        pen_style=PenStyle.MARKER,
        is_highlighter=False,
        fit_to_curve=False,
        tip_shape="ellipse",
        rotation_deg=0.0,
    )


def make_triangle_step2_stroke(p1: Point2D, p2: Point2D, p3: Point2D, color: ColorARGB, shape_size: int) -> Stroke:
    return Stroke(
        points=[p1, p2, p1, p3, p2, p3],
        color=color,
        width=float(shape_size),
        height=float(shape_size),
        pen_style=PenStyle.MARKER,
        is_highlighter=False,
        fit_to_curve=False,
        tip_shape="ellipse",
        rotation_deg=0.0,
    )


# ---------------------------------------------------------------------------
# Rotated Rectangle Point-Eraser (Interactive canvas EraseByPoint equivalent)
# ---------------------------------------------------------------------------

def _point_in_rotated_rect(
    px: float,
    py: float,
    cx: float,
    cy: float,
    half_w: float,
    half_h: float,
    cos_a: float,
    sin_a: float,
) -> bool:
    dx = px - cx
    dy = py - cy
    # Rotate point into eraser local coordinates
    lx = dx * cos_a + dy * sin_a
    ly = -dx * sin_a + dy * cos_a
    return abs(lx) <= half_w and abs(ly) <= half_h


def _segment_intersects_rotated_rect(
    p1: Point2D,
    p2: Point2D,
    cx: float,
    cy: float,
    half_w: float,
    half_h: float,
    cos_a: float,
    sin_a: float,
) -> bool:
    """Liang-Barsky clipping of segment p1->p2 against axis-aligned local rect [-hw, hw] x [-hh, hh]."""
    dx1 = p1[0] - cx
    dy1 = p1[1] - cy
    x1 = dx1 * cos_a + dy1 * sin_a
    y1 = -dx1 * sin_a + dy1 * cos_a

    dx2 = p2[0] - cx
    dy2 = p2[1] - cy
    x2 = dx2 * cos_a + dy2 * sin_a
    y2 = -dx2 * sin_a + dy2 * cos_a

    sx = x2 - x1
    sy = y2 - y1

    t0, t1 = 0.0, 1.0
    for p, q in (
        (-sx, x1 + half_w),
        (sx, half_w - x1),
        (-sy, y1 + half_h),
        (sy, half_h - y1),
    ):
        if abs(p) < 1e-9:
            if q < 0:
                return False
        else:
            r = q / p
            if p < 0:
                if r > t1:
                    return False
                if r > t0:
                    t0 = r
            else:
                if r < t0:
                    return False
                if r < t1:
                    t1 = r
    return t0 <= t1


def _subdivide_long_segments(points: Sequence[Point2D], max_step: float = 6.0) -> List[Point2D]:
    """Densify long straight segments (e.g., lines/rectangles) so EraseByPoint splits them smoothly."""
    if len(points) < 2:
        return list(points)
    out: List[Point2D] = [points[0]]
    for i in range(1, len(points)):
        x0, y0 = points[i - 1]
        x1, y1 = points[i]
        dist = math.hypot(x1 - x0, y1 - y0)
        if dist > max_step:
            steps = int(math.ceil(dist / max_step))
            for k in range(1, steps + 1):
                t = k / steps
                out.append((x0 + (x1 - x0) * t, y0 + (y1 - y0) * t))
        else:
            out.append((x1, y1))
    return out


def erase_strokes_by_point(
    strokes: List[Stroke],
    cx: float,
    cy: float,
    eraser_w: float,
    eraser_h: float,
    angle_deg: float = ERASER_ANGLE_DEG,
) -> Tuple[List[Stroke], bool]:
    """Erase stroke portions intersecting the rotated eraser rectangle.

    Returns (new_strokes, changed). Preserves unaffected strokes and splits
    partially hit strokes into clean remaining segments (exact smooth EraseByPoint UX).
    """
    rad = math.radians(angle_deg)
    cos_a = math.cos(rad)
    sin_a = math.sin(rad)
    half_w = eraser_w / 2.0
    half_h = eraser_h / 2.0
    bounding_r = math.hypot(half_w, half_h)

    new_strokes: List[Stroke] = []
    changed = False

    for stroke in strokes:
        pts = stroke.points
        if not pts:
            continue
        # Fast AABB reject
        pad = bounding_r + max(stroke.width, stroke.height) * 0.5
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        if cx + pad < min(xs) or cx - pad > max(xs) or cy + pad < min(ys) or cy - pad > max(ys):
            new_strokes.append(stroke)
            continue

        # Check if any segment actually hits the rotated eraser
        hit = False
        if len(pts) == 1:
            hit = _point_in_rotated_rect(pts[0][0], pts[0][1], cx, cy, half_w, half_h, cos_a, sin_a)
        else:
            for i in range(len(pts) - 1):
                if _segment_intersects_rotated_rect(pts[i], pts[i + 1], cx, cy, half_w, half_h, cos_a, sin_a):
                    hit = True
                    break

        if not hit:
            new_strokes.append(stroke)
            continue

        changed = True
        if len(pts) == 1:
            # Single dot hit -> removed
            continue

        # Densify so straight lines/shapes erase locally instead of vanishing whole
        dense = _subdivide_long_segments(pts, max_step=max(4.0, min(eraser_w, eraser_h) * 0.25))
        current_seg: List[Point2D] = []
        for pt in dense:
            inside = _point_in_rotated_rect(pt[0], pt[1], cx, cy, half_w, half_h, cos_a, sin_a)
            if inside:
                if len(current_seg) >= 2:
                    s_copy = stroke.clone()
                    s_copy.points = current_seg
                    new_strokes.append(s_copy)
                current_seg = []
            else:
                current_seg.append(pt)
        if len(current_seg) >= 2:
            s_copy = stroke.clone()
            s_copy.points = current_seg
            new_strokes.append(s_copy)

    return new_strokes, changed


# ---------------------------------------------------------------------------
# Multi-Layer Document & Exact FrameNo Undo/Redo State Machine
# ---------------------------------------------------------------------------

class CanvasDocument:
    """Manages strokes, curtain, background papers, placed library items,
    and the exact FrameNo + 8-flag Undo/Redo stack from TahtaKalem.
    """

    def __init__(self) -> None:
        self.strokes: List[Stroke] = []
        self.backgrounds: List[BackgroundItem] = []
        self.backgrounds_visible: bool = False

        self.library_items: List[LibraryItem] = []
        self.library_visible: bool = False

        self.curtain_visible: bool = False
        self.curtain_selecting: bool = False  # True while dragging (black 0.2 opacity)
        self.curtain_rect: RectTuple = (0.0, 0.0, 0.0, 0.0)

        # Master frame counter
        self.frame_no: int = 0

        # Undo frame stacks (matching motion arrays)
        self._erase_frames: List[Tuple[int, List[Stroke]]] = []
        self._curtain_added_frames: List[Tuple[int, RectTuple]] = []
        self._curtain_removed_frames: List[Tuple[int, RectTuple]] = []
        self._lib_added_frames: List[int] = []
        self._lib_collapsed_frames: List[int] = []
        self._bg_added_frames: List[int] = []
        self._bg_collapsed_frames: List[int] = []

        # Redo stacks
        self._redo_flags: List[UndoFlags] = []
        self._redo_strokes: List[Stroke] = []
        self._redo_stroke_collections: List[List[Stroke]] = []
        self._redo_curtains_added: List[RectTuple] = []
        self._redo_curtains_removed: List[RectTuple] = []

        # Eraser drag batching
        self.wait_for_eraser_mouse_up: bool = False

    @property
    def can_undo(self) -> bool:
        return self.frame_no > 0

    @property
    def can_redo(self) -> bool:
        return len(self._redo_flags) > 0

    def reset_redo(self) -> None:
        self._redo_flags.clear()
        self._redo_strokes.clear()
        self._redo_stroke_collections.clear()
        self._redo_curtains_added.clear()
        self._redo_curtains_removed.clear()

    def reset_undo(self) -> None:
        self.frame_no = 0
        self._erase_frames.clear()
        self._curtain_added_frames.clear()
        self._curtain_removed_frames.clear()
        self._lib_added_frames.clear()
        self._lib_collapsed_frames.clear()
        self._bg_added_frames.clear()
        self._bg_collapsed_frames.clear()
        self.wait_for_eraser_mouse_up = False

    def _clone_strokes(self) -> List[Stroke]:
        return [s.clone() for s in self.strokes]

    # --- Actions ---

    def add_stroke(self, stroke: Stroke) -> None:
        self.strokes.append(stroke)
        self.frame_no += 1
        if self._redo_flags:
            self.reset_redo()

    def add_strokes_as_frames(self, strokes: Sequence[Stroke]) -> None:
        """Each dash in DrawDashLine increments frame_no per stroke (exact motion behavior)."""
        for s in strokes:
            self.strokes.append(s)
            self.frame_no += 1
        if strokes and self._redo_flags:
            self.reset_redo()

    def remove_temp_strokes(self, count: int) -> None:
        """Remove temporary preview strokes during shape drag and restore frame_no."""
        for _ in range(count):
            if self.strokes:
                self.strokes.pop()
                self.frame_no = max(0, self.frame_no - 1)

    def erase_at(self, cx: float, cy: float, eraser_w: float, eraser_h: float) -> bool:
        """Apply point-eraser at (cx, cy). Batches entire drag into one undo frame."""
        new_strokes, changed = erase_strokes_by_point(self.strokes, cx, cy, eraser_w, eraser_h, ERASER_ANGLE_DEG)
        if not changed:
            return False
        if not self.wait_for_eraser_mouse_up:
            self.frame_no += 1
            if self._redo_flags:
                self.reset_redo()
            self._erase_frames.append((self.frame_no, self._clone_strokes()))
            self.wait_for_eraser_mouse_up = True
        self.strokes = new_strokes
        return True

    def end_erase_drag(self) -> None:
        self.wait_for_eraser_mouse_up = False

    def start_curtain_selection(self) -> bool:
        """Toggle curtain: if visible, removes it and returns False; else starts selection and returns True."""
        if self.curtain_visible:
            self.remove_curtain()
            return False
        self.frame_no += 1
        if self._redo_flags:
            self.reset_redo()
        self.curtain_visible = True
        self.curtain_selecting = True
        self.curtain_rect = (0.0, 0.0, 0.0, 0.0)
        return True

    def update_curtain_rect(self, p1: Point2D, p2: Point2D) -> None:
        x1 = float(round(min(p1[0], p2[0])))
        x2 = float(round(max(p1[0], p2[0])))
        y1 = float(round(min(p1[1], p2[1])))
        y2 = float(round(max(p1[1], p2[1])))
        self.curtain_rect = (x1, y1, x2 - x1, y2 - y1)

    def place_curtain(self) -> None:
        """Finalize curtain mask (turns opaque white) and record frame."""
        self.curtain_selecting = False
        self.curtain_visible = True
        self._curtain_added_frames.append((self.frame_no, self.curtain_rect))

    def cancel_curtain_selection(self) -> None:
        """Abort an unplaced curtain selection cleanly (e.g. if user switches tools mid-selection)."""
        if self.curtain_selecting:
            self.curtain_selecting = False
            self.curtain_visible = False
            self.curtain_rect = (0.0, 0.0, 0.0, 0.0)
            self.frame_no = max(0, self.frame_no - 1)

    def remove_curtain(self, increment_frame: bool = True) -> None:
        if not self.curtain_visible:
            return
        if increment_frame:
            self.frame_no += 1
            if self._redo_flags:
                self.reset_redo()
        self._curtain_removed_frames.append((self.frame_no, self.curtain_rect))
        self.curtain_visible = False
        self.curtain_selecting = False
        self.curtain_rect = (0.0, 0.0, 0.0, 0.0)

    def add_background_paper(self, image_path: str) -> None:
        self.backgrounds.append(BackgroundItem(image_path=image_path, visible=True))
        self.backgrounds_visible = True
        if self.curtain_visible:
            self.remove_curtain(increment_frame=True)
        self.frame_no += 1
        if self._redo_flags:
            self.reset_redo()
        self._bg_added_frames.append(self.frame_no)

    def place_library_item(
        self,
        image_path: str,
        x: float,
        y: float,
        width: float,
        height: float,
        scale_ratio: float,
        rotation_angle: float,
        removed_image_index: int = -1,
    ) -> int:
        if not self.library_visible:
            self.library_items.clear()
            self.library_visible = True
        else:
            # Prune trailing collapsed items from prior undone additions,
            # while keeping any item hidden because it is being re-placed (removed_image_index)
            while self.library_items and not self.library_items[-1].visible:
                idx = len(self.library_items) - 1
                if idx == removed_image_index:
                    break
                referenced = any(it.removed_image_index == idx for it in self.library_items[:-1])
                if referenced:
                    break
                self.library_items.pop()

        item = LibraryItem(
            image_path=image_path,
            x=x,
            y=y,
            width=width,
            height=height,
            scale_ratio=scale_ratio,
            rotation_angle=rotation_angle,
            visible=True,
            removed_image_index=removed_image_index,
        )
        self.library_items.append(item)
        self.frame_no += 1
        if self._redo_flags:
            self.reset_redo()
        self._lib_added_frames.append(self.frame_no)
        return len(self.library_items) - 1

    def hit_test_library_item(self, px: float, py: float) -> Optional[int]:
        """Find topmost visible placed library item containing point (px, py), accounting for rotation."""
        for idx in range(len(self.library_items) - 1, -1, -1):
            it = self.library_items[idx]
            if not it.visible:
                continue
            cx = it.x + it.width / 2.0
            cy = it.y + it.height / 2.0
            rad = math.radians(-it.rotation_angle)
            dx = px - cx
            dy = py - cy
            lx = dx * math.cos(rad) - dy * math.sin(rad)
            ly = dx * math.sin(rad) + dy * math.cos(rad)
            if abs(lx) <= it.width / 2.0 and abs(ly) <= it.height / 2.0:
                return idx
        return None

    def clear_canvas(self) -> bool:
        """Exact ClearCanvas(): collapses library, background, curtain, and clears strokes
        in a single unified Undo frame (so 1 Undo restores everything!).
        """
        any_cleared = False
        next_frame = self.frame_no + 1

        if self.library_visible and any(it.visible for it in self.library_items):
            self.library_visible = False
            self._lib_collapsed_frames.append(next_frame)
            any_cleared = True

        if self.backgrounds_visible and any(bg.visible for bg in self.backgrounds):
            self.backgrounds_visible = False
            self._bg_collapsed_frames.append(next_frame)
            any_cleared = True

        if self.curtain_visible:
            # Record curtain removal at next_frame without double-incrementing frame_no
            self._curtain_removed_frames.append((next_frame, self.curtain_rect))
            self.curtain_visible = False
            self.curtain_selecting = False
            self.curtain_rect = (0.0, 0.0, 0.0, 0.0)
            any_cleared = True

        if self.strokes:
            self._erase_frames.append((next_frame, self._clone_strokes()))
            self.strokes.clear()
            any_cleared = True

        if any_cleared:
            self.frame_no = next_frame
            if self._redo_flags:
                self.reset_redo()
        return any_cleared

    # --- Exact UndoIt() / RedoIt() ---

    def undo(self) -> bool:
        if self.frame_no <= 0:
            return False

        flags = UndoFlags()

        # 1. BackgroundPaperAdded
        if self._bg_added_frames and self._bg_added_frames[-1] == self.frame_no:
            flags.background_paper_added = True
            for i in range(len(self.backgrounds) - 1, -1, -1):
                if self.backgrounds[i].visible:
                    self.backgrounds[i].visible = False
                    break
            if not any(b.visible for b in self.backgrounds):
                self.backgrounds_visible = False
            self._bg_added_frames.pop()

        # 2. BackgroundCollapsed
        if self._bg_collapsed_frames and self._bg_collapsed_frames[-1] == self.frame_no:
            flags.background_collapsed = True
            self.backgrounds_visible = True
            self._bg_collapsed_frames.pop()

        # 3. LibraryItemAdded
        if self._lib_added_frames and self._lib_added_frames[-1] == self.frame_no:
            flags.library_item_added = True
            for i in range(len(self.library_items) - 1, -1, -1):
                if self.library_items[i].visible:
                    self.library_items[i].visible = False
                    rem = self.library_items[i].removed_image_index
                    if 0 <= rem < len(self.library_items):
                        self.library_items[rem].visible = True
                    break
            self._lib_added_frames.pop()

        # 4. LibraryCollapsed
        if self._lib_collapsed_frames and self._lib_collapsed_frames[-1] == self.frame_no:
            flags.library_collapsed = True
            self.library_visible = True
            self._lib_collapsed_frames.pop()

        # 5. CurtainAdded
        if self._curtain_added_frames and self._curtain_added_frames[-1][0] == self.frame_no:
            flags.curtain_added = True
            self._redo_curtains_added.append(self.curtain_rect)
            self.curtain_visible = False
            self.curtain_selecting = False
            self.curtain_rect = (0.0, 0.0, 0.0, 0.0)
            self._curtain_added_frames.pop()

        # 6. CurtainRemoved
        if self._curtain_removed_frames and self._curtain_removed_frames[-1][0] == self.frame_no:
            flags.curtain_removed = True
            _, prev_rect = self._curtain_removed_frames.pop()
            self._redo_curtains_removed.append(prev_rect)
            self.curtain_visible = True
            self.curtain_selecting = False
            self.curtain_rect = prev_rect

        # 7. Erase / StrokeCollection
        if self._erase_frames and self._erase_frames[-1][0] == self.frame_no:
            flags.stroke_collection = True
            _, prev_strokes = self._erase_frames.pop()
            self._redo_stroke_collections.append(self._clone_strokes())
            self.strokes = [s.clone() for s in prev_strokes]

        # 8. Stroke fallback
        if (
            self.strokes
            and not flags.curtain_added
            and not flags.curtain_removed
            and not flags.library_item_added
            and not flags.stroke_collection
            and not flags.background_paper_added
            and not flags.background_collapsed
            and not flags.library_collapsed
        ):
            flags.stroke = True
            self._redo_strokes.append(self.strokes.pop())

        self._redo_flags.append(flags)
        self.frame_no -= 1
        return True

    def redo(self) -> bool:
        if not self._redo_flags:
            return False

        flags = self._redo_flags.pop()
        next_frame = self.frame_no + 1

        # 1. BackgroundCollapsed
        if flags.background_collapsed:
            self.backgrounds_visible = False
            self._bg_collapsed_frames.append(next_frame)

        # 2. BackgroundPaperAdded
        if flags.background_paper_added:
            for bg in self.backgrounds:
                if not bg.visible:
                    bg.visible = True
                    self.backgrounds_visible = True
                    break
            self._bg_added_frames.append(next_frame)

        # 3. LibraryCollapsed
        if flags.library_collapsed:
            self.library_visible = False
            self._lib_collapsed_frames.append(next_frame)

        # 4. LibraryItemAdded
        if flags.library_item_added:
            for i in range(len(self.library_items)):
                if not self.library_items[i].visible:
                    # Make sure we only re-show the item that was undone (not a replaced earlier one)
                    # Find first hidden item that isn't replaced by a visible later item
                    replaced_by_visible = any(
                        other.visible and other.removed_image_index == i
                        for other in self.library_items[i + 1 :]
                    )
                    if replaced_by_visible:
                        continue
                    self.library_items[i].visible = True
                    self.library_visible = True
                    rem = self.library_items[i].removed_image_index
                    if 0 <= rem < len(self.library_items):
                        self.library_items[rem].visible = False
                    break
            self._lib_added_frames.append(next_frame)

        # 5. CurtainRemoved
        if flags.curtain_removed and self._redo_curtains_removed:
            prev_rect = self._redo_curtains_removed.pop()
            self._curtain_removed_frames.append((next_frame, prev_rect))
            self.curtain_visible = False
            self.curtain_selecting = False
            self.curtain_rect = (0.0, 0.0, 0.0, 0.0)

        # 6. CurtainAdded
        if flags.curtain_added and self._redo_curtains_added:
            rect = self._redo_curtains_added.pop()
            self._curtain_added_frames.append((next_frame, rect))
            self.curtain_visible = True
            self.curtain_selecting = False
            self.curtain_rect = rect

        # 7. StrokeCollection
        if flags.stroke_collection and self._redo_stroke_collections:
            self._erase_frames.append((next_frame, self._clone_strokes()))
            self.strokes = [s.clone() for s in self._redo_stroke_collections.pop()]

        # 8. Stroke
        if flags.stroke and self._redo_strokes:
            self.strokes.append(self._redo_strokes.pop())

        self.frame_no = next_frame
        return True

"""Fullscreen transparent drawing & overlay canvas window.

Renders all layers in exact TahtaKalem Z-order:
  1. Background papers (Arka Plan Sayfaları)
  2. Curtain spotlight mask (Xor hole)
  3. Placed library images (Görseller)
  4. Ink & shape strokes (Marker, 45° calligraphic Stylograph, translucent Highlighter)
  5. Active library transform widget (Move / Resize / Rotate)
  6. Eraser cursor preview (170° rotated rectangle)
  7. Active screen blue frame (rectFrame #0D9488 6px)
  8. 4-way radial gesture menu (cnvGesture) & gesture confirmation animation
"""

from __future__ import annotations

import math
import time
from typing import Callable, Dict, List, Optional, Tuple

from PyQt6.QtCore import (
    QEvent,
    QPointF,
    QRectF,
    Qt,
    QTimer,
    pyqtSignal,
)
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QCursor,
    QImage,
    QPainter,
    QPainterPath,
    QPainterPathStroker,
    QPen,
    QPixmap,
    QPolygonF,
    QTouchEvent,
)
from PyQt6.QtWidgets import QWidget

from .classroom_tools import (
    PX_PER_CM,
    InteractiveCompass,
    InteractiveProtractor,
    InteractiveRuler,
    LaserTrail,
)
from .constants import (
    ERASER_ANGLE_DEG,
    GESTURE_ACTIVATION_RADIUS,
    GESTURE_MAX_OPACITY,
    GESTURE_SHORT_MIN_OPACITY,
    GESTURE_THEME,
    DrawState,
    GestureDirection,
    PenStyle,
)
from .models import (
    CanvasDocument,
    Point2D,
    Stroke,
    fit_stroke_to_curve,
    make_arrow_stroke,
    make_dash_line_strokes,
    make_ellipse_stroke,
    make_line_stroke,
    make_rectangle_stroke,
    make_triangle_step1_stroke,
    make_triangle_step2_stroke,
)
from .papers import paint_vector_paper
from .platform_linux import overlay_window_flags, set_window_click_through
from .recognize import recognize_shape
from .settings import get_ui_asset


def _make_ink_tip_cursor(
    pen_style: PenStyle,
    ink_color: Tuple[int, int, int, int],
    ink_width: float,
    ink_height: float,
) -> QCursor:
    """Create exact Interactive canvas PenCursorManager ink-nib cursor ('minik boya parçası').

    Matches the active pen's exact color, size, shape, and 45-degree calligraphy tilt,
    with hotspot at the exact center of the nib:
      - Marker: circular colored ink dot matching ink_width x ink_height
      - Stylograph: 45-degree tilted elliptical calligraphy nib matching ink_width x ink_height
      - Highlighter: translucent colored rectangle with crisp 1px border
    """
    _, r, g, b = ink_color
    lum = 0.299 * r + 0.587 * g + 0.114 * b

    if pen_style == PenStyle.STYLOGRAPH:
        extent = (ink_width + ink_height) * 0.72 + 8.0
    else:
        extent = max(ink_width, ink_height) + 8.0
    sz = max(16, min(64, int(math.ceil(extent / 2.0)) * 2))
    cx = sz / 2.0
    cy = sz / 2.0
    max_span = float(sz - 6)

    pm = QPixmap(sz, sz)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    if pen_style == PenStyle.HIGHLIGHTER:
        w = max(4.0, min(ink_width, max_span))
        h = max(6.0, min(ink_height, max_span))
        rect = QRectF(cx - w / 2.0, cy - h / 2.0, w, h)
        p.setBrush(QBrush(QColor(r, g, b, 135)))
        p.setPen(QPen(QColor(45, 45, 45, 185), 1.0))
        p.drawRect(rect)
    elif pen_style == PenStyle.STYLOGRAPH:
        rx = max(1.2, min(ink_width / 2.0, max_span / 2.0))
        ry = max(2.2, min(ink_height / 2.0, max_span / 2.0))
        p.save()
        p.translate(cx, cy)
        p.rotate(45.0)
        # Subtle contrasting edge so nib is visible on both white & dark backgrounds
        edge = QColor(35, 35, 35, 215) if lum > 195 else QColor(255, 255, 255, 175)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(edge))
        p.drawEllipse(QPointF(0.0, 0.0), rx + 0.9, ry + 0.9)
        p.setBrush(QBrush(QColor(r, g, b, 255)))
        p.drawEllipse(QPointF(0.0, 0.0), rx, ry)
        p.restore()
    else:
        # Marker: circular colored ink dot
        rx = max(1.75, min(ink_width / 2.0, max_span / 2.0))
        ry = max(1.75, min(ink_height / 2.0, max_span / 2.0))
        edge = QColor(35, 35, 35, 215) if lum > 195 else QColor(255, 255, 255, 175)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(edge))
        p.drawEllipse(QPointF(cx, cy), rx + 0.9, ry + 0.9)
        p.setBrush(QBrush(QColor(r, g, b, 255)))
        p.drawEllipse(QPointF(cx, cy), rx, ry)

    p.end()
    return QCursor(pm, sz // 2, sz // 2)


def _smooth_curve_points(pts: List[Point2D]) -> List[Point2D]:
    """Subdivide polyline with quadratic Bezier midpoints (smooth FitToCurve=True smoothing)."""
    n = len(pts)
    if n < 3:
        return pts
    out: List[Point2D] = [pts[0]]
    for i in range(1, n - 1):
        p0 = ((pts[i - 1][0] + pts[i][0]) * 0.5, (pts[i - 1][1] + pts[i][1]) * 0.5) if i > 1 else pts[0]
        p1 = pts[i]
        p2 = ((pts[i][0] + pts[i + 1][0]) * 0.5, (pts[i][1] + pts[i + 1][1]) * 0.5) if i < n - 2 else pts[-1]
        for t in (0.33, 0.67, 1.0):
            u = 1.0 - t
            qx = u * u * p0[0] + 2.0 * u * t * p1[0] + t * t * p2[0]
            qy = u * u * p0[1] + 2.0 * u * t * p1[1] + t * t * p2[1]
            out.append((qx, qy))
    return out


def _draw_stylograph_stroke(painter: QPainter, stroke: Stroke) -> None:
    """Render true 45-degree rotated elliptical calligraphic nib stroke (exact smooth Stylograph)."""
    pts = _smooth_curve_points(stroke.points) if stroke.fit_to_curve else stroke.points
    if not pts:
        return
    a, r, g, b = stroke.color
    color = QColor(r, g, b, a)
    rx = max(0.35, stroke.width / 2.0)
    ry = max(0.35, stroke.height / 2.0)
    rad45 = math.radians(stroke.rotation_deg or 45.0)
    c45 = math.cos(rad45)
    s45 = math.sin(rad45)

    painter.save()
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QBrush(color))

    def draw_nib_at(px: float, py: float) -> None:
        painter.save()
        painter.translate(px, py)
        painter.rotate(stroke.rotation_deg or 45.0)
        painter.drawEllipse(QPointF(0.0, 0.0), rx, ry)
        painter.restore()

    draw_nib_at(pts[0][0], pts[0][1])
    for i in range(1, len(pts)):
        x0, y0 = pts[i - 1]
        x1, y1 = pts[i]
        dx = x1 - x0
        dy = y1 - y0
        if dx * dx + dy * dy < 0.01:
            continue
        # Exact support offset of rotated ellipse perpendicular to segment (dx, dy)
        nx = -dy
        ny = dx
        # Rotate normal into unrotated ellipse space by -45 deg
        nxp = nx * c45 + ny * s45
        nyp = -nx * s45 + ny * c45
        denom = math.hypot(rx * nxp, ry * nyp)
        if denom > 1e-9:
            qxp = (rx * rx * nxp) / denom
            qyp = (ry * ry * nyp) / denom
            # Rotate support point back by +45 deg
            ox = qxp * c45 - qyp * s45
            oy = qxp * s45 + qyp * c45
            poly = QPolygonF(
                [
                    QPointF(x0 + ox, y0 + oy),
                    QPointF(x1 + ox, y1 + oy),
                    QPointF(x1 - ox, y1 - oy),
                    QPointF(x0 - ox, y0 - oy),
                ]
            )
            painter.drawPolygon(poly)
        draw_nib_at(x1, y1)

    painter.restore()


def _draw_highlighter_stroke(painter: QPainter, stroke: Stroke) -> None:
    """Render translucent rectangular highlighter stroke without self-overlap darkening."""
    pts = _smooth_curve_points(stroke.points) if stroke.fit_to_curve else stroke.points
    if not pts:
        return
    _, r, g, b = stroke.color
    # Swept vertical-ish rectangular highlighter nib (W x H)
    hw = max(0.5, stroke.width / 2.0)
    hh = max(1.0, stroke.height / 2.0)

    # Compute tight bounding box for isolated alpha compositing
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    pad = int(math.ceil(max(hw, hh) + 4))
    min_x = int(math.floor(min(xs))) - pad
    min_y = int(math.floor(min(ys))) - pad
    max_x = int(math.ceil(max(xs))) + pad
    max_y = int(math.ceil(max(ys))) + pad
    img_w = max(1, max_x - min_x)
    img_h = max(1, max_y - min_y)

    # Cap isolated buffer for gigantic strokes; fallback to direct path if huge
    if img_w * img_h > 4_000_000:
        painter.save()
        pen = QPen(QColor(r, g, b, 115), stroke.height, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap, Qt.PenJoinStyle.BevelJoin)
        painter.setPen(pen)
        path = QPainterPath(QPointF(pts[0][0], pts[0][1]))
        for px, py in pts[1:]:
            path.lineTo(px, py)
        painter.drawPath(path)
        painter.restore()
        return

    buf = QImage(img_w, img_h, QImage.Format.Format_ARGB32_Premultiplied)
    buf.fill(Qt.GlobalColor.transparent)
    bp = QPainter(buf)
    bp.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    bp.setPen(Qt.PenStyle.NoPen)
    bp.setBrush(QBrush(QColor(r, g, b, 255)))
    bp.translate(-min_x, -min_y)

    # Sweep rectangle (-hw..hw, -hh..hh) along segments
    def draw_rect_at(px: float, py: float) -> None:
        bp.drawRect(QRectF(px - hw, py - hh, stroke.width, stroke.height))

    draw_rect_at(pts[0][0], pts[0][1])
    for i in range(1, len(pts)):
        x0, y0 = pts[i - 1]
        x1, y1 = pts[i]
        dx = x1 - x0
        dy = y1 - y0
        if dx * dx + dy * dy < 0.01:
            continue
        # Convex hull of two axis-aligned rectangles at p0 and p1
        if (dx >= 0 and dy >= 0) or (dx < 0 and dy < 0):
            # Top-right and bottom-left corners form the silhouette
            if dx < 0:
                x0, y0, x1, y1 = x1, y1, x0, y0
            poly = QPolygonF(
                [
                    QPointF(x0 - hw, y0 - hh),
                    QPointF(x0 + hw, y0 - hh),
                    QPointF(x1 + hw, y1 - hh),
                    QPointF(x1 + hw, y1 + hh),
                    QPointF(x1 - hw, y1 + hh),
                    QPointF(x0 - hw, y0 + hh),
                ]
            )
        else:
            if dx < 0:
                x0, y0, x1, y1 = x1, y1, x0, y0
            poly = QPolygonF(
                [
                    QPointF(x0 - hw, y0 + hh),
                    QPointF(x0 - hw, y0 - hh),
                    QPointF(x1 - hw, y1 - hh),
                    QPointF(x1 + hw, y1 - hh),
                    QPointF(x1 + hw, y1 + hh),
                    QPointF(x0 + hw, y0 + hh),
                ]
            )
        bp.drawPolygon(poly)
    bp.end()

    painter.save()
    painter.setOpacity(0.45)
    painter.drawImage(min_x, min_y, buf)
    painter.restore()


def paint_stroke(painter: QPainter, stroke: Stroke) -> None:
    """Paint any TahtaKalem stroke cleanly according to its PenStyle and attributes."""
    pts = stroke.points
    if not pts:
        return
    if stroke.is_highlighter or stroke.pen_style == PenStyle.HIGHLIGHTER:
        _draw_highlighter_stroke(painter, stroke)
        return
    if stroke.pen_style == PenStyle.STYLOGRAPH and abs(stroke.height - stroke.width) > 0.1:
        _draw_stylograph_stroke(painter, stroke)
        return

    a, r, g, b = stroke.color
    color = QColor(r, g, b, a)
    is_rect_tip = stroke.tip_shape == "rectangle"
    cap = Qt.PenCapStyle.SquareCap if is_rect_tip else Qt.PenCapStyle.RoundCap
    join = Qt.PenJoinStyle.MiterJoin if is_rect_tip else Qt.PenJoinStyle.RoundJoin

    painter.save()
    if len(pts) == 1:
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(color))
        rad = max(0.5, stroke.width / 2.0)
        if is_rect_tip:
            painter.drawRect(QRectF(pts[0][0] - rad, pts[0][1] - rad, rad * 2, rad * 2))
        else:
            painter.drawEllipse(QPointF(pts[0][0], pts[0][1]), rad, rad)
        painter.restore()
        return

    pen = QPen(color, max(1.0, stroke.width), Qt.PenStyle.SolidLine, cap, join)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)

    path = QPainterPath(QPointF(pts[0][0], pts[0][1]))
    if stroke.fit_to_curve and len(pts) >= 3:
        for i in range(1, len(pts) - 1):
            mx = (pts[i][0] + pts[i + 1][0]) / 2.0
            my = (pts[i][1] + pts[i + 1][1]) / 2.0
            path.quadTo(pts[i][0], pts[i][1], mx, my)
        path.lineTo(pts[-1][0], pts[-1][1])
    else:
        for px, py in pts[1:]:
            path.lineTo(px, py)
    painter.drawPath(path)
    painter.restore()


class ActiveLibraryState:
    """State for the currently editable library image (cnvLibrary)."""

    def __init__(self) -> None:
        self.visible: bool = False
        self.image_path: str = ""
        self.pixmap: Optional[QPixmap] = None
        self.base_width: float = 200.0
        self.base_height: float = 200.0
        self.scale_ratio: float = 1.0
        self.last_scale_ratio: float = 1.0
        self.rotation_angle: float = 0.0
        self.last_rotation_angle: float = 0.0
        self.margin_left: float = 200.0
        self.margin_top: float = 200.0
        self.reselected_index: int = -1

    @property
    def scaled_w(self) -> float:
        return self.base_width * self.scale_ratio

    @property
    def scaled_h(self) -> float:
        return self.base_height * self.scale_ratio

    @property
    def container_w(self) -> float:
        return self.scaled_w + 100.0

    @property
    def container_h(self) -> float:
        return self.scaled_h + 100.0

    @property
    def center(self) -> Point2D:
        return (self.margin_left + self.container_w / 2.0, self.margin_top + self.container_h / 2.0)

    def to_local(self, gx: float, gy: float) -> Point2D:
        """Transform global canvas point into unrotated cnvLibrary local coordinates."""
        cx, cy = self.center
        rad = math.radians(-self.rotation_angle)
        dx = gx - cx
        dy = gy - cy
        lx = dx * math.cos(rad) - dy * math.sin(rad) + self.container_w / 2.0
        ly = dx * math.sin(rad) + dy * math.cos(rad) + self.container_h / 2.0
        return (lx, ly)


class CanvasOverlayWindow(QWidget):
    """Fullscreen transparent drawing overlay window."""

    canvas_clicked = pyqtSignal()
    document_changed = pyqtSignal()
    curtain_placed = pyqtSignal()
    gesture_activated = pyqtSignal(int)         # GestureDirection value (1..4)
    short_gesture_summon = pyqtSignal(float, float)  # target (x, y)
    window_closed = pyqtSignal()

    def __init__(self, document: CanvasDocument) -> None:
        super().__init__(None, overlay_window_flags(is_tool=False))
        self.doc = document
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_AcceptTouchEvents, True)
        self.setMouseTracking(True)

        # Drawing tool state (kept in sync by TahtaKalemApp)
        self.draw_state: DrawState = DrawState.PEN
        self.pen_style: PenStyle = PenStyle.STYLOGRAPH
        self.ink_color: Tuple[int, int, int, int] = (255, 0, 0, 157)
        self.ink_width: float = 1.75
        self.ink_height: float = 6.0
        self.shape_size: int = 3
        self.eraser_w: float = 50.0
        self.eraser_h: float = 83.0
        self.is_gesture_enabled: bool = True
        self.is_short_gesture_enabled: bool = True
        self.smart_shape_enabled: bool = False
        self.vector_paper: str = "none"

        # Interactive v2.0 classroom tools on canvas
        self.ruler = InteractiveRuler()
        self.protractor = InteractiveProtractor()
        self.compass = InteractiveCompass()
        self.laser = LaserTrail()
        self._ruler_snapped_draw: bool = False
        self._ruler_draw_start: Point2D = (0.0, 0.0)
        self._ruler_draw_end: Point2D = (0.0, 0.0)
        self._laser_timer = QTimer(self)
        self._laser_timer.setInterval(16)
        self._laser_timer.timeout.connect(self._tick_laser)

        self._click_through: bool = True
        self._show_frame: bool = False

        # Smooth 60 FPS opacity animations matching smooth AnimationFadeIn / AnimationFadeOut
        self._anim_vals: Dict[str, float] = {
            "frame": 0.0,
            "curtain": 1.0,
            "bg": 1.0,
            "lib": 1.0,
            "lib_handles": 1.0,
            "gesture_icon": 0.0,
        }
        self._anims: Dict[str, Tuple[float, float, float, float, Optional[Callable[[], None]]]] = {}
        self._anim_timer = QTimer(self)
        self._anim_timer.setInterval(16)
        self._anim_timer.timeout.connect(self._tick_anims)

        # Active stroke / shape drawing state
        self._is_drawing: bool = False
        self._active_stroke: Optional[Stroke] = None
        self._p_start: Point2D = (0.0, 0.0)
        self._temp_stroke_count: int = 0
        self._triangle_step2: bool = False
        self._triangle_pts: List[Point2D] = [(0.0, 0.0), (0.0, 0.0), (0.0, 0.0)]
        self._triangle_step1_stroke: Optional[Stroke] = None

        # Eraser hover position
        self._hover_pos: Optional[Point2D] = None

        # Active library transform state
        self.active_lib = ActiveLibraryState()
        self._lib_drag_mode: Optional[str] = None  # "move", "resize", "rotate"
        self._lib_drag_anchor: Point2D = (0.0, 0.0)
        self._lib_rotate_base_angle: float = 0.0

        # Gesture radial overlay state
        self.gesture_visible: bool = False
        self._gesture_start: Point2D = (0.0, 0.0)
        self._gesture_dir: GestureDirection = GestureDirection.ABSENT
        self._gesture_radius: float = 0.0
        self._gesture_opacity: float = 0.0
        self._two_finger_active: bool = False

        # Gesture fade-out feedback icon (1250 ms)
        self._gesture_anim_pixmap: Optional[QPixmap] = None
        self._gesture_anim_pos: Point2D = (0.0, 0.0)
        self._gesture_anim_opacity: float = 0.0

        # Pixmap caches & dynamic smooth-style ink nib cursor cache
        self._image_cache: Dict[str, QPixmap] = {}
        self._resize_icon = QPixmap(str(get_ui_asset("resizeicon.png")))
        self._rotate_icon = QPixmap(str(get_ui_asset("rotateicon.png")))
        self._pen_cursor_key: Optional[Tuple[PenStyle, Tuple[int, int, int, int], float, float]] = None
        self._pen_cursor: QCursor = _make_ink_tip_cursor(
            self.pen_style, self.ink_color, self.ink_width, self.ink_height
        )

    def start_anim(
        self,
        key: str,
        duration_ms: float,
        start_val: float,
        end_val: float,
        on_done: Optional[Callable[[], None]] = None,
    ) -> None:
        self._anim_vals[key] = start_val
        if duration_ms <= 1.0:
            self._anim_vals[key] = end_val
            self._anims.pop(key, None)
            if on_done:
                on_done()
            self.update()
            return
        self._anims[key] = (time.monotonic() * 1000.0, float(duration_ms), start_val, end_val, on_done)
        if not self._anim_timer.isActive():
            self._anim_timer.start()
        self.update()

    def _tick_anims(self) -> None:
        now = time.monotonic() * 1000.0
        finished: List[Tuple[str, Optional[Callable[[], None]]]] = []
        for key, (t0, dur, v0, v1, cb) in list(self._anims.items()):
            t = min(1.0, max(0.0, (now - t0) / dur))
            self._anim_vals[key] = v0 + (v1 - v0) * t
            if t >= 1.0:
                finished.append((key, cb))
        for key, cb in finished:
            self._anims.pop(key, None)
            if cb:
                cb()
        if not self._anims:
            self._anim_timer.stop()
        self._gesture_anim_opacity = self._anim_vals.get("gesture_icon", 0.0)
        self.update()

    def update_cursor_for_state(self) -> None:
        if self._click_through:
            self.setCursor(Qt.CursorShape.ArrowCursor)
        elif self.draw_state == DrawState.PEN:
            key = (self.pen_style, self.ink_color, self.ink_width, self.ink_height)
            if key != self._pen_cursor_key:
                self._pen_cursor = _make_ink_tip_cursor(*key)
                self._pen_cursor_key = key
            self.setCursor(self._pen_cursor)
        elif self.draw_state == DrawState.ERASER:
            self.setCursor(Qt.CursorShape.BlankCursor)
        elif self.draw_state == DrawState.LASER:
            self.setCursor(Qt.CursorShape.CrossCursor)
        elif self.draw_state in (
            DrawState.LINE,
            DrawState.DASH_LINE,
            DrawState.ARROW,
            DrawState.RECTANGLE,
            DrawState.ELLIPSE,
            DrawState.TRIANGLE,
            DrawState.CURTAIN,
        ):
            self.setCursor(Qt.CursorShape.CrossCursor)
        else:
            self.setCursor(Qt.CursorShape.ArrowCursor)

    def _get_pixmap(self, path: str) -> QPixmap:
        pm = self._image_cache.get(path)
        if pm is None or pm.isNull():
            pm = QPixmap(path)
            self._image_cache[path] = pm
        return pm

    def set_click_through(self, enabled: bool) -> None:
        self._click_through = enabled
        set_window_click_through(self, enabled)
        self.update_cursor_for_state()
        self.update()

    def showEvent(self, ev) -> None:  # type: ignore[override]
        super().showEvent(ev)
        # Re-apply X11 XFixes ShapeInput once the window is mapped by the X server
        QTimer.singleShot(0, lambda: set_window_click_through(self, self._click_through))

    def closeEvent(self, ev) -> None:  # type: ignore[override]
        self.window_closed.emit()
        super().closeEvent(ev)

    def set_show_frame(self, visible: bool) -> None:
        self._show_frame = visible
        if visible:
            # Smooth: AnimationFadeIn(rectFrame, 200, 0.0, 1.0)
            self.start_anim("frame", 200, 0.0, 1.0)
        else:
            # Smooth: AnimationFadeOut(rectFrame, 100, 1.0, 0.0)
            self.start_anim("frame", 100, self._anim_vals.get("frame", 1.0), 0.0)

    def animate_curtain_selection(self) -> None:
        # Smooth: AnimationFadeIn(gridCurtain, 200, 0.0, 0.2)
        self.start_anim("curtain", 200, 0.0, 0.2)

    def animate_curtain_placed(self) -> None:
        # Smooth: AnimationFadeIn(gridCurtain, 1, 0.2, 1.0)
        self.start_anim("curtain", 1, 0.2, 1.0)

    def animate_background_fade_in(self) -> None:
        # Smooth: AnimationFadeIn(img, 300, 0.0, 1.0)
        self.start_anim("bg", 300, 0.0, 1.0)

    def cancel_triangle(self) -> None:
        """Exact CancelDrawingOfTriangle()."""
        if self._triangle_step2:
            self._triangle_step2 = False
            if self._triangle_step1_stroke is not None and self._triangle_step1_stroke in self.doc.strokes:
                self.doc.strokes.remove(self._triangle_step1_stroke)
            self._triangle_step1_stroke = None
            self.update()

    # --- Library Management ---

    def open_library_image(self, image_path: str) -> bool:
        pm = QPixmap(image_path)
        if pm.isNull():
            return False
        if self.active_lib.visible:
            self.commit_active_library()

        if pm.width() >= pm.height():
            w = 200.0
            h = 200.0 * (pm.height() / max(1.0, float(pm.width())))
        else:
            h = 200.0
            w = 200.0 * (pm.width() / max(1.0, float(pm.height())))

        self.active_lib = ActiveLibraryState()
        self.active_lib.visible = True
        self.active_lib.image_path = image_path
        self.active_lib.pixmap = pm
        self.active_lib.base_width = w
        self.active_lib.base_height = h
        self.active_lib.scale_ratio = 1.0
        self.active_lib.last_scale_ratio = 1.0
        self.active_lib.rotation_angle = 0.0
        self.active_lib.last_rotation_angle = 0.0
        self.active_lib.margin_left = float(round((self.width() - self.active_lib.container_w) / 2.0))
        self.active_lib.margin_top = float(round((self.height() - self.active_lib.container_h) / 2.0))
        self.active_lib.reselected_index = -1
        self._anim_vals["lib_handles"] = 1.0
        self.start_anim("lib", 300, 0.0, 1.0)
        return True

    def commit_active_library(self) -> None:
        """Exact PlaceLibraryImageToBack()."""
        if not self.active_lib.visible:
            return
        al = self.active_lib
        self.doc.place_library_item(
            image_path=al.image_path,
            x=al.margin_left + 50.0,
            y=al.margin_top + 50.0,
            width=al.scaled_w,
            height=al.scaled_h,
            scale_ratio=al.scale_ratio,
            rotation_angle=al.rotation_angle,
            removed_image_index=al.reselected_index,
        )
        al.visible = False
        self._lib_drag_mode = None
        self.document_changed.emit()
        self.update()

    def reselect_library_at(self, px: float, py: float) -> bool:
        """Exact ReselectLibrary(Point) triggered on right-click up."""
        if not self.doc.library_visible:
            return False
        idx = self.doc.hit_test_library_item(px, py)
        if idx is None:
            return False
        if self.active_lib.visible:
            self.commit_active_library()

        item = self.doc.library_items[idx]
        pm = self._get_pixmap(item.image_path)
        if pm.isNull():
            return False

        item.visible = False
        self.active_lib = ActiveLibraryState()
        self.active_lib.visible = True
        self.active_lib.image_path = item.image_path
        self.active_lib.pixmap = pm
        self.active_lib.base_width = item.width
        self.active_lib.base_height = item.height
        self.active_lib.scale_ratio = 1.0
        self.active_lib.last_scale_ratio = 1.0
        self.active_lib.rotation_angle = item.rotation_angle
        self.active_lib.last_rotation_angle = item.rotation_angle
        self.active_lib.margin_left = float(round(item.x - 50.0))
        self.active_lib.margin_top = float(round(item.y - 50.0))
        self.active_lib.reselected_index = idx
        self._anim_vals["lib"] = 1.0
        self.start_anim("lib_handles", 300, 0.0, 1.0)
        return True

    # --- Gesture Radial Menu ---

    def gesture_down(self, pos: Point2D) -> None:
        if not self.is_gesture_enabled or self.active_lib.visible:
            return
        self.canvas_clicked.emit()
        self._gesture_start = pos
        self._gesture_dir = GestureDirection.ABSENT
        self._gesture_radius = 0.0
        self._gesture_opacity = 0.0
        self.gesture_visible = True
        self.update()

    def gesture_move(self, pos: Point2D) -> None:
        if not self.gesture_visible:
            return
        dx = pos[0] - self._gesture_start[0]
        dy = pos[1] - self._gesture_start[1]
        self._gesture_dir = GestureDirection.ABSENT

        if abs(dx) > abs(dy):
            d = abs(dx)
            cand = GestureDirection.RIGHT if dx > 0 else GestureDirection.LEFT
        else:
            d = abs(dy)
            cand = GestureDirection.DOWN if dy > 0 else GestureDirection.UP

        if d > GESTURE_ACTIVATION_RADIUS:
            d = GESTURE_ACTIVATION_RADIUS
            self._gesture_dir = cand
        else:
            self._gesture_dir = GestureDirection.ABSENT

        self._gesture_radius = d
        self._gesture_opacity = GESTURE_MAX_OPACITY * (d * d) / (GESTURE_ACTIVATION_RADIUS * GESTURE_ACTIVATION_RADIUS)
        # Keep display quadrant for wedge visualization even while d <= 125
        self._gesture_visual_dir = cand if d > 2.0 else GestureDirection.ABSENT

        # Cancel any in-progress shape stroke if gesture becomes visible (> 0.05)
        if self._gesture_opacity > GESTURE_SHORT_MIN_OPACITY and self._is_drawing:
            if self._temp_stroke_count > 0:
                self.doc.remove_temp_strokes(self._temp_stroke_count)
                self._temp_stroke_count = 0
            self._is_drawing = False
            self._active_stroke = None
            self.cancel_triangle()

        self.update()

    def gesture_up(self) -> None:
        if not self.gesture_visible:
            return
        chosen = self._gesture_dir
        opacity = self._gesture_opacity
        start = self._gesture_start

        self.gesture_visible = False
        self._gesture_dir = GestureDirection.ABSENT
        self._gesture_radius = 0.0
        self._gesture_opacity = 0.0

        # Short-gesture summon: 0.05 < opacity && SelectedGesture == Absent
        if self.is_short_gesture_enabled and opacity > GESTURE_SHORT_MIN_OPACITY and chosen == GestureDirection.ABSENT:
            self.short_gesture_summon.emit(start[0], start[1])
            self.update()
            return

        if chosen != GestureDirection.ABSENT:
            theme = GESTURE_THEME[self.pen_style]
            key_map = {
                GestureDirection.LEFT: ("left", (10, 93)),
                GestureDirection.UP: ("up", (93, 10)),
                GestureDirection.RIGHT: ("right", (177, 93)),
                GestureDirection.DOWN: ("down", (93, 177)),
            }
            tkey, (ox, oy) = key_map[chosen]
            icon_name = theme[tkey][0]
            self._gesture_anim_pixmap = QPixmap(str(get_ui_asset(icon_name)))
            self._gesture_anim_pos = (round(start[0] - 125.0) + ox, round(start[1] - 125.0) + oy)
            self._gesture_anim_opacity = 1.0
            self.start_anim("gesture_icon", 1250, 1.0, 0.0, on_done=self.clear_gesture_animation)
            self.gesture_activated.emit(int(chosen))

        self.update()

    def clear_gesture_animation(self) -> None:
        self._anims.pop("gesture_icon", None)
        self._anim_vals["gesture_icon"] = 0.0
        self._gesture_anim_opacity = 0.0
        self._gesture_anim_pixmap = None

    # --- Pointer & Touch Events ---

    def event(self, ev: QEvent) -> bool:
        etype = ev.type()
        if etype in (QEvent.Type.TouchBegin, QEvent.Type.TouchUpdate, QEvent.Type.TouchEnd, QEvent.Type.TouchCancel):
            if self._handle_touch(ev):  # type: ignore[arg-type]
                return True
        return super().event(ev)

    def _handle_touch(self, ev: QTouchEvent) -> bool:
        pts = ev.points()
        if len(pts) >= 2 and self.is_gesture_enabled and not self.active_lib.visible:
            p2 = pts[1].position()
            pos = (p2.x(), p2.y())
            if not self._two_finger_active:
                self._two_finger_active = True
                # Cancel any 1-finger ink stroke that started on touch 0
                self._is_drawing = False
                self._active_stroke = None
                self.gesture_down(pos)
            else:
                self.gesture_move(pos)
            return True
        if self._two_finger_active and (
            ev.type() in (QEvent.Type.TouchEnd, QEvent.Type.TouchCancel) or len(pts) < 2
        ):
            self._two_finger_active = False
            self.gesture_up()
            return True
        return False

    def mousePressEvent(self, ev) -> None:  # type: ignore[override]
        if self._click_through:
            ev.ignore()
            return
        pos = (float(ev.position().x()), float(ev.position().y()))

        if ev.button() == Qt.MouseButton.RightButton:
            self.gesture_down(pos)
            ev.accept()
            return

        if ev.button() != Qt.MouseButton.LeftButton:
            return

        self.canvas_clicked.emit()

        # Check active library interaction first
        if self.active_lib.visible:
            lx, ly = self.active_lib.to_local(pos[0], pos[1])
            al = self.active_lib
            # Top-left rotate icon (0..50, 0..50)
            if 0 <= lx <= 50 and 0 <= ly <= 50:
                self._lib_drag_mode = "rotate"
                cx, cy = al.center
                hx, hy = al.margin_left + 25.0, al.margin_top + 25.0
                self._lib_drag_anchor = (cx, cy)
                self._lib_rotate_base_angle = self._calc_angle_deg(cx, cy, pos[0], pos[1]) - al.rotation_angle
                ev.accept()
                return
            # Bottom-right resize icon (container_w-50..container_w, container_h-50..container_h)
            if al.container_w - 50 <= lx <= al.container_w and al.container_h - 50 <= ly <= al.container_h:
                self._lib_drag_mode = "resize"
                self._lib_drag_anchor = pos
                ev.accept()
                return
            # Interior move frame (25..container_w-25, 25..container_h-25)
            if 25 <= lx <= al.container_w - 25 and 25 <= ly <= al.container_h - 25:
                self._lib_drag_mode = "move"
                self._lib_drag_anchor = pos
                ev.accept()
                return
            # Clicked outside -> commit library image to back!
            self.commit_active_library()
            ev.accept()
            return

        # Check interactive Compass / Protractor / Ruler handles before canvas drawing
        if self.compass.visible:
            chit = self.compass.hit_test(pos[0], pos[1])
            if chit == "close":
                self.compass.visible = False
                self.document_changed.emit()
                self.update()
                ev.accept()
                return
            if chit is not None:
                self.compass.begin_drag(chit, pos)
                self.update()
                ev.accept()
                return

        if self.protractor.visible:
            phit = self.protractor.hit_test(pos[0], pos[1])
            if phit == "close":
                self.protractor.visible = False
                self.document_changed.emit()
                self.update()
                ev.accept()
                return
            if phit is not None:
                self.protractor.begin_drag(phit, pos)
                self.update()
                ev.accept()
                return

        if self.ruler.visible:
            if self.draw_state == DrawState.PEN and self.ruler.is_near_top_edge(pos[0], pos[1]):
                snapped = self.ruler.snap_to_top_edge(pos[0], pos[1])
                self._p_start = snapped
                self._ruler_draw_start = snapped
                self._ruler_draw_end = snapped
                self._ruler_snapped_draw = True
                self._is_drawing = True
                self._active_stroke = Stroke(
                    points=[snapped, snapped],
                    color=self.ink_color,
                    width=max(2.0, self.ink_width),
                    height=max(2.0, self.ink_height),
                    pen_style=PenStyle.MARKER,
                    is_highlighter=(self.pen_style == PenStyle.HIGHLIGHTER),
                    fit_to_curve=False,
                    tip_shape="ellipse",
                )
                self.update()
                ev.accept()
                return
            rhit = self.ruler.hit_test(pos[0], pos[1])
            if rhit == "close":
                self.ruler.visible = False
                self.document_changed.emit()
                self.update()
                ev.accept()
                return
            if rhit is not None:
                self.ruler.begin_drag(rhit, pos)
                self.update()
                ev.accept()
                return

        self._p_start = pos
        self._is_drawing = True
        self._temp_stroke_count = 0

        if self.draw_state == DrawState.LASER:
            self.laser.add_point(pos[0], pos[1])
            if not self._laser_timer.isActive():
                self._laser_timer.start()
            self.update()
        elif self.draw_state == DrawState.PEN:
            self._active_stroke = Stroke(
                points=[pos],
                color=self.ink_color,
                width=self.ink_width,
                height=self.ink_height,
                pen_style=self.pen_style,
                is_highlighter=(self.pen_style == PenStyle.HIGHLIGHTER),
                fit_to_curve=True,
                tip_shape="rectangle" if self.pen_style == PenStyle.HIGHLIGHTER else "ellipse",
                rotation_deg=45.0 if self.pen_style == PenStyle.STYLOGRAPH else 0.0,
            )
            self.update()
        elif self.draw_state == DrawState.ERASER:
            self._hover_pos = pos
            if self.doc.erase_at(pos[0], pos[1], self.eraser_w, self.eraser_h):
                self.document_changed.emit()
            self.update()
        elif self.draw_state == DrawState.CURTAIN:
            self.doc.update_curtain_rect(pos, pos)
            self.update()
        ev.accept()

    def mouseMoveEvent(self, ev) -> None:  # type: ignore[override]
        pos = (float(ev.position().x()), float(ev.position().y()))
        self._hover_pos = pos

        if self.gesture_visible and (ev.buttons() & Qt.MouseButton.RightButton):
            self.gesture_move(pos)
            ev.accept()
            return

        if self._lib_drag_mode and (ev.buttons() & Qt.MouseButton.LeftButton):
            al = self.active_lib
            if self._lib_drag_mode == "move":
                al.margin_left += pos[0] - self._lib_drag_anchor[0]
                al.margin_top += pos[1] - self._lib_drag_anchor[1]
                self._lib_drag_anchor = pos
            elif self._lib_drag_mode == "resize":
                dx = pos[0] - self._lib_drag_anchor[0]
                new_scale = max(0.1, dx / max(1.0, al.base_width) + al.last_scale_ratio)
                al.scale_ratio = new_scale
            elif self._lib_drag_mode == "rotate":
                cx, cy = self._lib_drag_anchor
                ang = self._calc_angle_deg(cx, cy, pos[0], pos[1])
                al.rotation_angle = ang - self._lib_rotate_base_angle
            self.update()
            ev.accept()
            return

        if self.compass.drag_mode and (ev.buttons() & Qt.MouseButton.LeftButton):
            self.compass.update_drag(pos)
            self.update()
            ev.accept()
            return

        if self.protractor.drag_mode and (ev.buttons() & Qt.MouseButton.LeftButton):
            self.protractor.update_drag(pos)
            self.update()
            ev.accept()
            return

        if self.ruler.drag_mode and (ev.buttons() & Qt.MouseButton.LeftButton):
            self.ruler.update_drag(pos)
            self.update()
            ev.accept()
            return

        if self.draw_state == DrawState.ERASER:
            if self._is_drawing and (ev.buttons() & Qt.MouseButton.LeftButton):
                if self.doc.erase_at(pos[0], pos[1], self.eraser_w, self.eraser_h):
                    self.document_changed.emit()
            self.update()
            ev.accept()
            return

        if not self._is_drawing or not (ev.buttons() & Qt.MouseButton.LeftButton):
            return

        if self.draw_state == DrawState.LASER:
            self.laser.add_point(pos[0], pos[1])
            if not self._laser_timer.isActive():
                self._laser_timer.start()
            self.update()
        elif self._ruler_snapped_draw and self._active_stroke is not None:
            snapped = self.ruler.snap_to_top_edge(pos[0], pos[1])
            self._ruler_draw_end = snapped
            self._active_stroke.points = [self._ruler_draw_start, snapped]
            self.update()
        elif self.draw_state == DrawState.PEN and self._active_stroke is not None:
            last = self._active_stroke.points[-1]
            if math.hypot(pos[0] - last[0], pos[1] - last[1]) >= 2.5:
                self._active_stroke.points.append(pos)
                self.update()
        elif self.draw_state == DrawState.CURTAIN:
            self.doc.update_curtain_rect(self._p_start, pos)
            self.update()
        elif self.draw_state in (
            DrawState.LINE,
            DrawState.DASH_LINE,
            DrawState.ARROW,
            DrawState.RECTANGLE,
            DrawState.ELLIPSE,
            DrawState.TRIANGLE,
        ):
            self._update_shape_preview(pos)
        ev.accept()

    def mouseReleaseEvent(self, ev) -> None:  # type: ignore[override]
        pos = (float(ev.position().x()), float(ev.position().y()))

        if ev.button() == Qt.MouseButton.RightButton:
            was_short_or_none = self._gesture_dir == GestureDirection.ABSENT and self._gesture_opacity <= GESTURE_SHORT_MIN_OPACITY
            if self.gesture_visible:
                self.gesture_up()
            if was_short_or_none and self.doc.library_visible:
                self.reselect_library_at(pos[0], pos[1])
            ev.accept()
            return

        if ev.button() != Qt.MouseButton.LeftButton:
            return

        if self._lib_drag_mode:
            if self._lib_drag_mode == "resize":
                self.active_lib.last_scale_ratio = self.active_lib.scale_ratio
            elif self._lib_drag_mode == "rotate":
                self.active_lib.last_rotation_angle = self.active_lib.rotation_angle
            self._lib_drag_mode = None
            ev.accept()
            return

        if self.compass.drag_mode:
            was_draw = self.compass.drag_mode == "draw"
            arc_pts = self.compass.end_drag()
            if was_draw and len(arc_pts) >= 2:
                arc_stroke = Stroke(
                    points=arc_pts,
                    color=self.ink_color,
                    width=max(2.0, float(self.shape_size)),
                    height=max(2.0, float(self.shape_size)),
                    pen_style=PenStyle.MARKER,
                    fit_to_curve=False,
                    tip_shape="ellipse",
                )
                self.doc.add_stroke(arc_stroke)
                self.document_changed.emit()
            self.update()
            ev.accept()
            return

        if self.protractor.drag_mode:
            self.protractor.end_drag()
            ev.accept()
            return

        if self.ruler.drag_mode:
            self.ruler.end_drag()
            ev.accept()
            return

        if self.draw_state == DrawState.ERASER:
            self.doc.end_erase_drag()
            self._is_drawing = False
            ev.accept()
            return

        if not self._is_drawing:
            return

        if self.draw_state == DrawState.LASER:
            self._is_drawing = False
            ev.accept()
            return

        if self._ruler_snapped_draw and self._active_stroke is not None:
            self._ruler_snapped_draw = False
            self.doc.add_stroke(self._active_stroke)
            self._active_stroke = None
            self.document_changed.emit()
        elif self.draw_state == DrawState.PEN and self._active_stroke is not None:
            recognized: Optional[Stroke] = None
            if self.smart_shape_enabled and not self._active_stroke.is_highlighter and len(self._active_stroke.points) >= 6:
                recognized = recognize_shape(self._active_stroke.points, self.ink_color, max(2.0, float(self.shape_size)))
            if recognized is not None:
                self.doc.add_stroke(recognized)
            else:
                if self._active_stroke.fit_to_curve and len(self._active_stroke.points) >= 3:
                    eps = 2.2 if self._active_stroke.is_highlighter else 1.8
                    self._active_stroke.points = fit_stroke_to_curve(self._active_stroke.points, epsilon=eps, subdivisions=6)
                    self._active_stroke.fit_to_curve = False
                self.doc.add_stroke(self._active_stroke)
            self._active_stroke = None
            self.document_changed.emit()
        elif self.draw_state == DrawState.TRIANGLE:
            if not self._triangle_step2:
                if self._triangle_step1_stroke is not None:
                    self._triangle_step2 = True
            else:
                self._triangle_step2 = False
                self._triangle_step1_stroke = None
                self._temp_stroke_count = 0
                self.document_changed.emit()
        elif self.draw_state == DrawState.CURTAIN:
            self.doc.place_curtain()
            self.animate_curtain_placed()
            self.curtain_placed.emit()
            self.document_changed.emit()
        elif self.draw_state in (DrawState.LINE, DrawState.DASH_LINE, DrawState.ARROW, DrawState.RECTANGLE, DrawState.ELLIPSE):
            self._temp_stroke_count = 0
            self.document_changed.emit()

        self._is_drawing = False
        self.update()
        ev.accept()

    def leaveEvent(self, ev) -> None:  # type: ignore[override]
        self._hover_pos = None
        if self.gesture_visible:
            self.gesture_up()
        self.update()
        super().leaveEvent(ev)

    def _update_shape_preview(self, pos: Point2D) -> None:
        if self.draw_state == DrawState.TRIANGLE:
            if not self._triangle_step2:
                # Step 1: edge p1 -> p2 (no frame_no increment yet, exact motion behavior)
                self._triangle_pts[0] = self._p_start
                self._triangle_pts[1] = pos
                if self._triangle_step1_stroke is not None and self._triangle_step1_stroke in self.doc.strokes:
                    self.doc.strokes.remove(self._triangle_step1_stroke)
                st = make_triangle_step1_stroke(self._p_start, pos, self.ink_color, self.shape_size)
                self._triangle_step1_stroke = st
                self.doc.strokes.append(st)
                if self.doc.can_redo:
                    self.doc.reset_redo()
            else:
                # Step 2: full triangle (p1, p2, p3)
                self._triangle_pts[2] = pos
                if self._triangle_step1_stroke is not None and self._triangle_step1_stroke in self.doc.strokes:
                    self.doc.strokes.remove(self._triangle_step1_stroke)
                    self._triangle_step1_stroke = None
                if self._temp_stroke_count > 0:
                    self.doc.remove_temp_strokes(self._temp_stroke_count)
                st2 = make_triangle_step2_stroke(
                    self._triangle_pts[0], self._triangle_pts[1], pos, self.ink_color, self.shape_size
                )
                self.doc.add_stroke(st2)
                self._temp_stroke_count = 1
            self.update()
            return

        if self._temp_stroke_count > 0:
            self.doc.remove_temp_strokes(self._temp_stroke_count)
            self._temp_stroke_count = 0

        if self.draw_state == DrawState.LINE:
            st = make_line_stroke(self._p_start, pos, self.ink_color, self.shape_size)
            self.doc.add_stroke(st)
            self._temp_stroke_count = 1
        elif self.draw_state == DrawState.DASH_LINE:
            dashes = make_dash_line_strokes(self._p_start, pos, self.ink_color, self.shape_size)
            self.doc.add_strokes_as_frames(dashes)
            self._temp_stroke_count = len(dashes)
        elif self.draw_state == DrawState.ARROW:
            st = make_arrow_stroke(self._p_start, pos, self.ink_color, self.shape_size)
            self.doc.add_stroke(st)
            self._temp_stroke_count = 1
        elif self.draw_state == DrawState.RECTANGLE:
            st = make_rectangle_stroke(self._p_start, pos, self.ink_color, self.shape_size)
            self.doc.add_stroke(st)
            self._temp_stroke_count = 1
        elif self.draw_state == DrawState.ELLIPSE:
            st = make_ellipse_stroke(self._p_start, pos, self.ink_color, self.shape_size)
            self.doc.add_stroke(st)
            self._temp_stroke_count = 1
        self.update()

    @staticmethod
    def _calc_angle_deg(cx: float, cy: float, px: float, py: float) -> float:
        deg = math.degrees(math.atan2(py - cy, px - cx))
        if deg < 0:
            deg += 360.0
        return deg

    # --- Painting ---

    def paintEvent(self, ev) -> None:  # type: ignore[override]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        # 0. Hit-testable almost-invisible backdrop when active (exact smooth ARGB(1,0,0,0))
        if not self._click_through:
            painter.fillRect(self.rect(), QColor(0, 0, 0, 1))

        # 0.5. Resolution-independent 4K Vector Paper Background
        if self.vector_paper and self.vector_paper != "none":
            paint_vector_paper(painter, QRectF(self.rect()), self.vector_paper)

        # 1. Background Papers (gridBackgroundPaper)
        if self.doc.backgrounds_visible:
            visible_bgs = [bg for bg in self.doc.backgrounds if bg.visible]
            for idx, bg in enumerate(visible_bgs):
                pm = self._get_pixmap(bg.image_path)
                if not pm.isNull():
                    if idx == len(visible_bgs) - 1 and self._anim_vals.get("bg", 1.0) < 1.0:
                        painter.save()
                        painter.setOpacity(self._anim_vals["bg"])
                        painter.drawPixmap(self.rect(), pm)
                        painter.restore()
                    else:
                        painter.drawPixmap(self.rect(), pm)

        # 2. Curtain (gridCurtain - Xor spotlight hole)
        if self.doc.curtain_visible:
            self._paint_curtain(painter)

        # 3. Placed Library Images (gridLibraryBack)
        if self.doc.library_visible:
            for item in self.doc.library_items:
                if not item.visible:
                    continue
                pm = self._get_pixmap(item.image_path)
                if pm.isNull():
                    continue
                painter.save()
                cx = item.x + item.width / 2.0
                cy = item.y + item.height / 2.0
                painter.translate(cx, cy)
                painter.rotate(item.rotation_angle)
                target = QRectF(-item.width / 2.0, -item.height / 2.0, item.width, item.height)
                painter.drawPixmap(target, pm, QRectF(pm.rect()))
                painter.restore()

        # 4. Strokes (inkCanvas)
        for stroke in self.doc.strokes:
            paint_stroke(painter, stroke)
        if self._active_stroke is not None:
            paint_stroke(painter, self._active_stroke)

        # 5. Active Library interactive frame (cnvLibrary)
        if self.active_lib.visible and self.active_lib.pixmap is not None:
            self._paint_active_library(painter)

        # 5.5. Interactive Classroom Tools (Ruler, Protractor, Compass + live compass arc)
        if self.ruler.visible:
            self.ruler.paint(painter)
            if self._ruler_snapped_draw:
                dist_cm = math.hypot(
                    self._ruler_draw_end[0] - self._ruler_draw_start[0],
                    self._ruler_draw_end[1] - self._ruler_draw_start[1],
                ) / PX_PER_CM
                mx = (self._ruler_draw_start[0] + self._ruler_draw_end[0]) / 2.0
                my = (self._ruler_draw_start[1] + self._ruler_draw_end[1]) / 2.0 - 26.0
                painter.save()
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(QColor(15, 23, 42, 210)))
                painter.drawRoundedRect(QRectF(mx - 34, my - 11, 68, 22), 6, 6)
                painter.setPen(QColor("#FFFFFF"))
                painter.drawText(QRectF(mx - 34, my - 11, 68, 22), Qt.AlignmentFlag.AlignCenter, f"{dist_cm:.1f} cm")
                painter.restore()
        if self.protractor.visible:
            self.protractor.paint(painter)
        if self.compass.visible:
            if len(self.compass.arc_points) >= 2:
                preview_arc = Stroke(
                    points=self.compass.arc_points,
                    color=self.ink_color,
                    width=max(2.0, float(self.shape_size)),
                    height=max(2.0, float(self.shape_size)),
                    pen_style=PenStyle.MARKER,
                    fit_to_curve=False,
                )
                paint_stroke(painter, preview_arc)
            self.compass.paint(painter, self.ink_color)

        # 5.6. Fading Laser Pointer Trail
        if self.laser.points:
            self.laser.paint(painter)

        # 6. Rotated Eraser cursor outline
        if not self._click_through and self.draw_state == DrawState.ERASER and self._hover_pos is not None:
            self._paint_eraser_cursor(painter, self._hover_pos)

        # 7. Active Screen Blue Frame (rectFrame: #0D9488, 6px, animated 200ms in / 100ms out)
        frame_op = self._anim_vals.get("frame", 1.0 if self._show_frame else 0.0)
        if frame_op > 0.01:
            painter.save()
            painter.setOpacity(frame_op)
            pen = QPen(QColor(0x0D, 0x94, 0x88, 230), 6.0)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(QRectF(3.0, 3.0, self.width() - 6.0, self.height() - 6.0))
            painter.restore()

        # 8. Radial 4-way Gesture Menu (cnvGesture) & Confirmation Animation
        if self.gesture_visible and self._gesture_opacity > 0.005:
            self._paint_gesture_menu(painter)
        if self._gesture_anim_pixmap is not None and self._gesture_anim_opacity > 0.0:
            painter.save()
            painter.setOpacity(self._gesture_anim_opacity)
            painter.drawPixmap(
                QRectF(self._gesture_anim_pos[0], self._gesture_anim_pos[1], 63.0, 63.0),
                self._gesture_anim_pixmap,
                QRectF(self._gesture_anim_pixmap.rect()),
            )
            painter.restore()

        painter.end()

    def _tick_laser(self) -> None:
        if not self.laser.prune():
            self._laser_timer.stop()
        self.update()

    def _paint_curtain(self, painter: QPainter) -> None:
        painter.save()
        full_path = QPainterPath()
        full_path.addRect(QRectF(0, 0, self.width(), self.height()))
        rx, ry, rw, rh = self.doc.curtain_rect
        if rw > 0 and rh > 0:
            hole = QPainterPath()
            hole.addRect(QRectF(rx, ry, rw, rh))
            mask_path = full_path.subtracted(hole)
        else:
            mask_path = full_path

        if self.doc.curtain_selecting:
            painter.setOpacity(self._anim_vals.get("curtain", 0.2))
            painter.fillPath(mask_path, QBrush(QColor(0, 0, 0, 255)))
        else:
            painter.setOpacity(1.0)
            painter.fillPath(mask_path, QBrush(QColor(255, 255, 255, 255)))

        if rw > 0 and rh > 0:
            painter.setOpacity(1.0)
            painter.setPen(QPen(QColor(0, 0, 255, 255), 0.75))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(QRectF(rx, ry, rw, rh))
        painter.restore()

    def _paint_active_library(self, painter: QPainter) -> None:
        al = self.active_lib
        painter.save()
        painter.setOpacity(self._anim_vals.get("lib", 1.0))
        cx, cy = al.center
        painter.translate(cx, cy)
        painter.rotate(al.rotation_angle)
        painter.translate(-al.container_w / 2.0, -al.container_h / 2.0)

        # Image itself
        if al.pixmap is not None:
            img_rect = QRectF(50.0, 50.0, al.scaled_w, al.scaled_h)
            painter.drawPixmap(img_rect, al.pixmap, QRectF(al.pixmap.rect()))

        # Crimson rounded border & handles (animated 300ms fade-in on reselect)
        h_op = self._anim_vals.get("lib_handles", 1.0)
        painter.setOpacity(self._anim_vals.get("lib", 1.0) * h_op)
        border_rect = QRectF(25.0, 25.0, al.scaled_w + 50.0, al.scaled_h + 50.0)
        painter.setPen(QPen(QColor(0xDC, 0x14, 0x3C, 255), 3.0))
        painter.setBrush(QBrush(QColor(255, 255, 255, 10)))
        painter.drawRoundedRect(border_rect, 5.0, 5.0)

        # Rotate handle top-left (0, 0, 50, 50)
        if not self._rotate_icon.isNull():
            painter.drawPixmap(QRectF(0.0, 0.0, 50.0, 50.0), self._rotate_icon, QRectF(self._rotate_icon.rect()))

        # Resize handle bottom-right
        if not self._resize_icon.isNull():
            painter.drawPixmap(
                QRectF(al.container_w - 50.0, al.container_h - 50.0, 50.0, 50.0),
                self._resize_icon,
                QRectF(self._resize_icon.rect()),
            )
        painter.restore()

    def _paint_eraser_cursor(self, painter: QPainter, pos: Point2D) -> None:
        painter.save()
        painter.translate(pos[0], pos[1])
        painter.rotate(ERASER_ANGLE_DEG)
        rect = QRectF(-self.eraser_w / 2.0, -self.eraser_h / 2.0, self.eraser_w, self.eraser_h)
        painter.setPen(QPen(QColor(40, 40, 40, 200), 1.5))
        painter.setBrush(QBrush(QColor(255, 255, 255, 110)))
        painter.drawRect(rect)
        painter.restore()

    def _paint_gesture_menu(self, painter: QPainter) -> None:
        painter.save()
        painter.setOpacity(self._gesture_opacity)
        cx, cy = self._gesture_start
        left = round(cx - 125.0)
        top = round(cy - 125.0)
        painter.translate(left, top)

        theme = GESTURE_THEME[self.pen_style]
        vis_dir = getattr(self, "_gesture_visual_dir", GestureDirection.ABSENT)
        if vis_dir != GestureDirection.ABSENT and self._gesture_radius > 2.0:
            # Draw expanding 90-degree quadrant wedge
            dir_angles = {
                GestureDirection.RIGHT: (-45 * 16, 90 * 16, "right"),
                GestureDirection.UP: (45 * 16, 90 * 16, "up"),
                GestureDirection.LEFT: (135 * 16, 90 * 16, "left"),
                GestureDirection.DOWN: (225 * 16, 90 * 16, "down"),
            }
            start_a, span_a, tkey = dir_angles[vis_dir]
            r, g, b = theme[tkey][1]
            rad = self._gesture_radius
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(QColor(r, g, b, 200)))
            painter.drawPie(QRectF(125.0 - rad, 125.0 - rad, rad * 2.0, rad * 2.0), start_a, span_a)

        # Outer orange ring (#0D9488, 2px)
        painter.setPen(QPen(QColor(0xF0, 0x5A, 0x28, 255), 2.0))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(QRectF(1.0, 1.0, 248.0, 248.0))

        # Inner center circle (Margin=100 => 50x50, fill #0D9488, stroke white 2px)
        painter.setPen(QPen(QColor(255, 255, 255, 255), 2.0))
        painter.setBrush(QBrush(QColor(0xF0, 0x5A, 0x28, 255)))
        painter.drawEllipse(QRectF(100.0, 100.0, 50.0, 50.0))

        # 4 Quadrant icons at exact layout positions
        quad_icons = [
            ("left", 10.0, 93.0),
            ("up", 93.0, 10.0),
            ("right", 177.0, 93.0),
            ("down", 93.0, 177.0),
        ]
        for tkey, ix, iy in quad_icons:
            pm = self._get_pixmap(str(get_ui_asset(theme[tkey][0])))
            if not pm.isNull():
                painter.drawPixmap(QRectF(ix, iy, 63.0, 63.0), pm, QRectF(pm.rect()))

        painter.restore()

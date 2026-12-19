"""Interactive classroom tools for TahtaKalem v2.0:
- InteractiveRuler: draggable, rotatable 15 cm ruler with pen-edge straight-line snapping
- InteractiveProtractor: draggable, rotatable, scalable 180-degree protractor
- InteractiveCompass: draggable pivot, adjustable radius, sweeps real circular arc strokes
- LaserTrail: fading red glowing laser pointer
- ClassroomTimerWidget: floating countdown & stopwatch widget
- QrShareDialog: LAN HTTP + QR code sharing popup
- ScreenSnipOverlay: Wayland/X11 desktop screenshot cropper -> drops crop onto canvas
- BottomToolsDock: compact floating bottom page & classroom tools bar
"""

from __future__ import annotations

import math
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from typing import List, Optional, Tuple

from PyQt6.QtCore import QPointF, QRect, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QImage,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
)
from PyQt6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .i18n import tr_text
from .models import Point2D
from .papers import VECTOR_PAPERS
from .platform_linux import overlay_window_flags
from .qr import render_qr_pixmap
from .settings import get_config_dir
from .share import BoardShareServer

ACCENT_HEX = "#0D9488"
ACCENT = QColor("#0D9488")
SLATE = QColor("#0F172A")
PX_PER_CM = 30.0


# ---------------------------------------------------------------------------
# 1. Interactive Ruler (with edge snapping for crisp straight-line drawing)
# ---------------------------------------------------------------------------

class InteractiveRuler:
    """Translucent 15 cm ruler rendered directly on CanvasOverlayWindow."""

    def __init__(self) -> None:
        self.visible: bool = False
        self.cx: float = 520.0
        self.cy: float = 340.0
        self.length: float = 480.0  # 16 cm total, 15 cm graduated
        self.height: float = 72.0
        self.angle_deg: float = 0.0
        self.drag_mode: Optional[str] = None  # "move", "rotate"
        self._drag_anchor: Point2D = (0.0, 0.0)
        self._orig_pos: Point2D = (0.0, 0.0)
        self._orig_angle: float = 0.0

    def to_local(self, gx: float, gy: float) -> Point2D:
        dx, dy = gx - self.cx, gy - self.cy
        rad = math.radians(-self.angle_deg)
        return (dx * math.cos(rad) - dy * math.sin(rad), dx * math.sin(rad) + dy * math.cos(rad))

    def to_global(self, lx: float, ly: float) -> Point2D:
        rad = math.radians(self.angle_deg)
        return (self.cx + lx * math.cos(rad) - ly * math.sin(rad), self.cy + lx * math.sin(rad) + ly * math.cos(rad))

    def hit_test(self, gx: float, gy: float) -> Optional[str]:
        if not self.visible:
            return None
        lx, ly = self.to_local(gx, gy)
        hw, hh = self.length / 2.0, self.height / 2.0
        # Close button on left-bottom corner
        if math.hypot(lx - (-hw + 18), ly - (hh - 18)) <= 14.0:
            return "close"
        # Rotate handle on right side
        if math.hypot(lx - (hw - 20), ly - (hh - 20)) <= 18.0:
            return "rotate"
        if -hw <= lx <= hw and -hh <= ly <= hh:
            return "move"
        return None

    def is_near_top_edge(self, gx: float, gy: float, tolerance: float = 18.0) -> bool:
        if not self.visible:
            return False
        lx, ly = self.to_local(gx, gy)
        hw, hh = self.length / 2.0, self.height / 2.0
        return (-hw - 12.0) <= lx <= (hw + 12.0) and abs(ly - (-hh)) <= tolerance

    def snap_to_top_edge(self, gx: float, gy: float) -> Point2D:
        lx, _ = self.to_local(gx, gy)
        hw, hh = self.length / 2.0, self.height / 2.0
        lx = max(-hw, min(hw, lx))
        return self.to_global(lx, -hh - 2.0)

    def begin_drag(self, mode: str, pos: Point2D) -> None:
        self.drag_mode = mode
        self._drag_anchor = pos
        self._orig_pos = (self.cx, self.cy)
        self._orig_angle = self.angle_deg

    def update_drag(self, pos: Point2D) -> None:
        if self.drag_mode == "move":
            self.cx = self._orig_pos[0] + (pos[0] - self._drag_anchor[0])
            self.cy = self._orig_pos[1] + (pos[1] - self._drag_anchor[1])
        elif self.drag_mode == "rotate":
            a0 = math.degrees(math.atan2(self._drag_anchor[1] - self.cy, self._drag_anchor[0] - self.cx))
            a1 = math.degrees(math.atan2(pos[1] - self.cy, pos[0] - self.cx))
            ang = (self._orig_angle + (a1 - a0)) % 360.0
            for snap in (0.0, 45.0, 90.0, 135.0, 180.0, 225.0, 270.0, 315.0, 360.0):
                if abs(ang - snap) < 2.2:
                    ang = snap % 360.0
                    break
            self.angle_deg = ang

    def end_drag(self) -> None:
        self.drag_mode = None

    def paint(self, p: QPainter) -> None:
        if not self.visible:
            return
        hw, hh = self.length / 2.0, self.height / 2.0
        p.save()
        p.translate(self.cx, self.cy)
        p.rotate(self.angle_deg)

        # Translucent amber acrylic body
        p.setPen(QPen(QColor("#0F172A"), 1.8))
        p.setBrush(QBrush(QColor(254, 243, 199, 210)))
        p.drawRoundedRect(QRectF(-hw, -hh, self.length, self.height), 6, 6)

        # Highlight top drawing edge
        p.setPen(QPen(ACCENT, 2.5))
        p.drawLine(QPointF(-hw + 4, -hh), QPointF(hw - 4, -hh))

        # Millimeter & centimeter ticks (0..15 cm)
        start_x = -hw + 15.0
        p.setFont(QFont("Sans Serif", 9, QFont.Weight.Bold))
        for mm in range(0, 151):
            tx = start_x + mm * (PX_PER_CM / 10.0)
            th = 20.0 if mm % 10 == 0 else (13.0 if mm % 5 == 0 else 8.0)
            p.setPen(QPen(SLATE, 1.5 if mm % 10 == 0 else 0.9))
            p.drawLine(QPointF(tx, -hh), QPointF(tx, -hh + th))
            if mm % 10 == 0:
                p.drawText(QRectF(tx - 12, -hh + 21, 24, 16), Qt.AlignmentFlag.AlignCenter, str(mm // 10))

        # Angle readout center-bottom
        p.setPen(QColor("#475569"))
        p.setFont(QFont("Sans Serif", 9, QFont.Weight.Bold))
        p.drawText(QRectF(-55, hh - 24, 110, 18), Qt.AlignmentFlag.AlignCenter, f"{self.angle_deg:.0f}°  •  cm")

        # Close button (left-bottom)
        p.setPen(QPen(QColor("#EF4444"), 1.5))
        p.setBrush(QBrush(QColor(255, 255, 255, 225)))
        p.drawEllipse(QPointF(-hw + 18, hh - 18), 10, 10)
        p.drawLine(QPointF(-hw + 14, hh - 22), QPointF(-hw + 22, hh - 14))
        p.drawLine(QPointF(-hw + 22, hh - 22), QPointF(-hw + 14, hh - 14))

        # Rotate handle (right-bottom)
        p.setPen(QPen(ACCENT, 1.8))
        p.setBrush(QBrush(QColor(255, 255, 255, 235)))
        p.drawEllipse(QPointF(hw - 20, hh - 20), 12, 12)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(QRectF(hw - 26, hh - 26, 12, 12), 30 * 16, 260 * 16)
        p.restore()


# ---------------------------------------------------------------------------
# 2. Interactive Protractor (draggable, rotatable, resizable 180 deg)
# ---------------------------------------------------------------------------

class InteractiveProtractor:
    """Translucent 180-degree classroom protractor rendered on CanvasOverlayWindow."""

    def __init__(self) -> None:
        self.visible: bool = False
        self.cx: float = 640.0
        self.cy: float = 460.0
        self.radius: float = 185.0
        self.angle_deg: float = 0.0
        self.drag_mode: Optional[str] = None  # "move", "rotate", "resize"
        self._drag_anchor: Point2D = (0.0, 0.0)
        self._orig_pos: Point2D = (0.0, 0.0)
        self._orig_angle: float = 0.0
        self._orig_radius: float = 185.0

    def to_local(self, gx: float, gy: float) -> Point2D:
        dx, dy = gx - self.cx, gy - self.cy
        rad = math.radians(-self.angle_deg)
        return (dx * math.cos(rad) - dy * math.sin(rad), dx * math.sin(rad) + dy * math.cos(rad))

    def hit_test(self, gx: float, gy: float) -> Optional[str]:
        if not self.visible:
            return None
        lx, ly = self.to_local(gx, gy)
        # Close button near left base
        if math.hypot(lx - (-self.radius + 24), ly - (-16)) <= 13.0:
            return "close"
        # Rotate handle near right base
        if math.hypot(lx - (self.radius - 24), ly - (-16)) <= 16.0:
            return "rotate"
        # Resize handle at top (0, -radius)
        if math.hypot(lx - 0.0, ly - (-self.radius)) <= 16.0:
            return "resize"
        d = math.hypot(lx, ly)
        if ly <= 10.0 and d <= self.radius + 6.0:
            return "move"
        return None

    def begin_drag(self, mode: str, pos: Point2D) -> None:
        self.drag_mode = mode
        self._drag_anchor = pos
        self._orig_pos = (self.cx, self.cy)
        self._orig_angle = self.angle_deg
        self._orig_radius = self.radius

    def update_drag(self, pos: Point2D) -> None:
        if self.drag_mode == "move":
            self.cx = self._orig_pos[0] + (pos[0] - self._drag_anchor[0])
            self.cy = self._orig_pos[1] + (pos[1] - self._drag_anchor[1])
        elif self.drag_mode == "rotate":
            a0 = math.degrees(math.atan2(self._drag_anchor[1] - self.cy, self._drag_anchor[0] - self.cx))
            a1 = math.degrees(math.atan2(pos[1] - self.cy, pos[0] - self.cx))
            self.angle_deg = (self._orig_angle + (a1 - a0)) % 360.0
        elif self.drag_mode == "resize":
            d = math.hypot(pos[0] - self.cx, pos[1] - self.cy)
            self.radius = max(115.0, min(320.0, d))

    def end_drag(self) -> None:
        self.drag_mode = None

    def paint(self, p: QPainter) -> None:
        if not self.visible:
            return
        r = self.radius
        p.save()
        p.translate(self.cx, self.cy)
        p.rotate(self.angle_deg)

        outer = QPainterPath(QPointF(-r, 0.0))
        outer.arcTo(QRectF(-r, -r, 2 * r, 2 * r), 180.0, -180.0)
        outer.closeSubpath()
        p.setPen(QPen(SLATE, 2.0))
        p.setBrush(QBrush(QColor(224, 242, 254, 175)))
        p.drawPath(outer)

        ir = r * 0.46
        inner = QPainterPath(QPointF(-ir, 0.0))
        inner.arcTo(QRectF(-ir, -ir, 2 * ir, 2 * ir), 180.0, -180.0)
        inner.closeSubpath()
        p.setBrush(QBrush(QColor(255, 255, 255, 195)))
        p.drawPath(inner)

        # Degree ticks
        p.setFont(QFont("Sans Serif", 8, QFont.Weight.Bold))
        for deg in range(0, 181, 5):
            rad = math.radians(deg)
            tl = 18.0 if deg % 30 == 0 else (12.0 if deg % 10 == 0 else 7.0)
            p.setPen(QPen(SLATE, 1.5 if deg % 10 == 0 else 0.9))
            p.drawLine(
                QPointF(r * math.cos(rad), -r * math.sin(rad)),
                QPointF((r - tl) * math.cos(rad), -(r - tl) * math.sin(rad)),
            )
            if deg % 30 == 0 and deg not in (0, 180):
                tx = (r - 32.0) * math.cos(rad)
                ty = -(r - 32.0) * math.sin(rad)
                p.drawText(QRectF(tx - 16, ty - 9, 32, 18), Qt.AlignmentFlag.AlignCenter, f"{deg}°")

        # Center crosshair
        p.setPen(QPen(QColor("#EF4444"), 2.0))
        p.drawLine(QPointF(-8, 0), QPointF(8, 0))
        p.drawLine(QPointF(0, -8), QPointF(0, 4))

        # Close button (left), Rotate (right), Resize (top)
        p.setPen(QPen(QColor("#EF4444"), 1.5))
        p.setBrush(QBrush(QColor(255, 255, 255, 230)))
        p.drawEllipse(QPointF(-r + 24, -16), 10, 10)
        p.drawLine(QPointF(-r + 20, -20), QPointF(-r + 28, -12))
        p.drawLine(QPointF(-r + 28, -20), QPointF(-r + 20, -12))

        p.setPen(QPen(ACCENT, 1.8))
        p.drawEllipse(QPointF(r - 24, -16), 11, 11)
        p.drawArc(QRectF(r - 30, -22, 12, 12), 30 * 16, 260 * 16)

        p.drawEllipse(QPointF(0, -r), 9, 9)
        p.restore()


# ---------------------------------------------------------------------------
# 3. Interactive Compass (sweeps real circular arc strokes onto canvas!)
# ---------------------------------------------------------------------------

class InteractiveCompass:
    """Interactive drafting compass that sweeps real arcs onto the whiteboard."""

    def __init__(self) -> None:
        self.visible: bool = False
        self.cx: float = 540.0
        self.cy: float = 360.0
        self.radius: float = 135.0
        self.arm_angle_deg: float = -25.0
        self.drag_mode: Optional[str] = None  # "pivot", "radius", "draw"
        self.arc_points: List[Point2D] = []
        self._last_draw_angle: float = 0.0

    @property
    def tip_pos(self) -> Point2D:
        rad = math.radians(self.arm_angle_deg)
        return (self.cx + self.radius * math.cos(rad), self.cy + self.radius * math.sin(rad))

    @property
    def radius_knob_pos(self) -> Point2D:
        rad = math.radians(self.arm_angle_deg)
        return (self.cx + self.radius * 0.58 * math.cos(rad), self.cy + self.radius * 0.58 * math.sin(rad))

    @property
    def close_pos(self) -> Point2D:
        return (self.cx, self.cy - 42.0)

    def hit_test(self, gx: float, gy: float) -> Optional[str]:
        if not self.visible:
            return None
        cx0, cy0 = self.close_pos
        if math.hypot(gx - cx0, gy - cy0) <= 13.0:
            return "close"
        tx, ty = self.tip_pos
        if math.hypot(gx - tx, gy - ty) <= 22.0:
            return "draw"
        rx, ry = self.radius_knob_pos
        if math.hypot(gx - rx, gy - ry) <= 18.0:
            return "radius"
        if math.hypot(gx - self.cx, gy - self.cy) <= 24.0:
            return "pivot"
        return None

    def begin_drag(self, mode: str, pos: Point2D) -> None:
        self.drag_mode = mode
        if mode == "draw":
            self._last_draw_angle = math.degrees(math.atan2(pos[1] - self.cy, pos[0] - self.cx))
            self.arm_angle_deg = self._last_draw_angle
            self.arc_points = [self.tip_pos]

    def update_drag(self, pos: Point2D) -> None:
        if self.drag_mode == "pivot":
            self.cx, self.cy = pos[0], pos[1]
        elif self.drag_mode == "radius":
            d = math.hypot(pos[0] - self.cx, pos[1] - self.cy)
            self.radius = max(35.0, min(360.0, d / 0.58))
            self.arm_angle_deg = math.degrees(math.atan2(pos[1] - self.cy, pos[0] - self.cx))
        elif self.drag_mode == "draw":
            new_ang = math.degrees(math.atan2(pos[1] - self.cy, pos[0] - self.cx))
            diff = (new_ang - self._last_draw_angle + 180.0) % 360.0 - 180.0
            steps = max(1, int(abs(diff) / 3.0))
            for k in range(1, steps + 1):
                a = self._last_draw_angle + diff * (k / steps)
                rad = math.radians(a)
                self.arc_points.append((self.cx + self.radius * math.cos(rad), self.cy + self.radius * math.sin(rad)))
            self._last_draw_angle = new_ang
            self.arm_angle_deg = new_ang

    def end_drag(self) -> List[Point2D]:
        pts = list(self.arc_points)
        self.arc_points.clear()
        self.drag_mode = None
        return pts

    def paint(self, p: QPainter, active_color: Tuple[int, int, int, int]) -> None:
        if not self.visible:
            return
        tx, ty = self.tip_pos
        rx, ry = self.radius_knob_pos
        # Apex point forming compass V-legs above midpoint
        mx, my = (self.cx + tx) / 2.0, (self.cy + ty) / 2.0
        apex_x, apex_y = mx, my - max(65.0, self.radius * 0.65)

        p.save()
        # Faint guide circle
        p.setPen(QPen(QColor(13, 148, 136, 95), 1.3, Qt.PenStyle.DashLine))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QPointF(self.cx, self.cy), self.radius, self.radius)

        # Compass legs
        p.setPen(QPen(SLATE, 4.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(self.cx, self.cy), QPointF(apex_x, apex_y))
        p.drawLine(QPointF(apex_x, apex_y), QPointF(tx, ty))
        p.setPen(QPen(QColor("#94A3B8"), 2.0))
        p.drawLine(QPointF(self.cx, self.cy), QPointF(tx, ty))

        # Top hinge
        p.setPen(QPen(SLATE, 2.0))
        p.setBrush(QBrush(ACCENT))
        p.drawEllipse(QPointF(apex_x, apex_y), 9, 9)

        # Pivot needle handle
        p.setPen(QPen(SLATE, 2.0))
        p.setBrush(QBrush(QColor("#FFFFFF")))
        p.drawEllipse(QPointF(self.cx, self.cy), 11, 11)
        p.setBrush(QBrush(QColor("#EF4444")))
        p.drawEllipse(QPointF(self.cx, self.cy), 4, 4)

        # Radius adjuster knob
        p.setPen(QPen(ACCENT, 2.0))
        p.setBrush(QBrush(QColor("#F0FDFA")))
        p.drawEllipse(QPointF(rx, ry), 10, 10)

        # Pencil draw knob (in active ink color!)
        _, cr, cg, cb = active_color
        p.setPen(QPen(SLATE, 2.0))
        p.setBrush(QBrush(QColor(cr, cg, cb)))
        p.drawEllipse(QPointF(tx, ty), 12, 12)

        # Radius readout pill
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor(15, 23, 42, 195)))
        p.drawRoundedRect(QRectF(self.cx + 16, self.cy - 24, 72, 20), 5, 5)
        p.setPen(QColor("#FFFFFF"))
        p.setFont(QFont("Sans Serif", 9, QFont.Weight.Bold))
        p.drawText(QRectF(self.cx + 16, self.cy - 24, 72, 20), Qt.AlignmentFlag.AlignCenter, f"r={self.radius / PX_PER_CM:.1f} cm")

        # Close badge above pivot
        cx0, cy0 = self.close_pos
        p.setPen(QPen(QColor("#EF4444"), 1.5))
        p.setBrush(QBrush(QColor(255, 255, 255, 235)))
        p.drawEllipse(QPointF(cx0, cy0), 10, 10)
        p.drawLine(QPointF(cx0 - 4, cy0 - 4), QPointF(cx0 + 4, cy0 + 4))
        p.drawLine(QPointF(cx0 + 4, cy0 - 4), QPointF(cx0 - 4, cy0 + 4))
        p.restore()


# ---------------------------------------------------------------------------
# 4. Laser Pointer Trail (fades out cleanly after 1100 ms)
# ---------------------------------------------------------------------------

class LaserTrail:
    """Glowing red laser pointer trail with smooth time-based fade-out."""

    def __init__(self, lifetime_ms: float = 1100.0) -> None:
        self.lifetime_ms = lifetime_ms
        self.points: List[Tuple[float, float, float]] = []

    def add_point(self, x: float, y: float) -> None:
        now = time.monotonic() * 1000.0
        self.points.append((x, y, now))
        self.prune(now)

    def prune(self, now_ms: Optional[float] = None) -> bool:
        now = (time.monotonic() * 1000.0) if now_ms is None else now_ms
        cutoff = now - self.lifetime_ms
        self.points = [pt for pt in self.points if pt[2] >= cutoff]
        return bool(self.points)

    def paint(self, p: QPainter) -> None:
        if not self.points:
            return
        now = time.monotonic() * 1000.0
        p.save()
        for i in range(1, len(self.points)):
            x0, y0, _ = self.points[i - 1]
            x1, y1, t1 = self.points[i]
            age = max(0.0, min(1.0, (now - t1) / self.lifetime_ms))
            alpha = 1.0 - age
            if alpha <= 0.02:
                continue
            p.setPen(QPen(QColor(239, 68, 68, int(alpha * 130)), 11.0 * alpha + 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(x0, y0), QPointF(x1, y1))
            p.setPen(QPen(QColor(255, 255, 255, int(alpha * 235)), 3.2 * alpha + 0.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(x0, y0), QPointF(x1, y1))

        # Bright laser dot at head
        hx, hy, ht = self.points[-1]
        head_a = max(0.0, 1.0 - (now - ht) / self.lifetime_ms)
        if head_a > 0.05:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(QColor(239, 68, 68, int(head_a * 210))))
            p.drawEllipse(QPointF(hx, hy), 8.0, 8.0)
            p.setBrush(QBrush(QColor(255, 255, 255, int(head_a * 255))))
            p.drawEllipse(QPointF(hx, hy), 3.2, 3.2)
        p.restore()


# ---------------------------------------------------------------------------
# 5. Classroom Countdown & Stopwatch Widget
# ---------------------------------------------------------------------------

class ClassroomTimerWidget(QWidget):
    """Draggable floating countdown timer & stopwatch for classroom activities."""

    def __init__(self, lang: str = "tr") -> None:
        super().__init__(None, overlay_window_flags(is_tool=True))
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedSize(276, 152)
        self._lang = lang
        self._mode: str = "countdown"  # or "stopwatch"
        self._remaining_sec: int = 300
        self._elapsed_sec: int = 0
        self._running: bool = False
        self._finished_flash: bool = False
        self._drag_offset: Optional[QPointF] = None

        self._tick_timer = QTimer(self)
        self._tick_timer.setInterval(1000)
        self._tick_timer.timeout.connect(self._on_tick)

        root = QFrame(self)
        root.setObjectName("timerRoot")
        root.setGeometry(4, 4, 268, 144)
        root.setStyleSheet(
            "QFrame#timerRoot { background: #FFFFFF; border: 2px solid #0D9488; border-radius: 10px; }"
        )
        self._root = root

        lay = QVBoxLayout(root)
        lay.setContentsMargins(10, 6, 10, 8)
        lay.setSpacing(6)

        # Header
        hdr = QHBoxLayout()
        self._lbl_title = QLabel(tr_text(lang, "timer_title"))
        self._lbl_title.setStyleSheet("color: #0D9488; font-weight: bold; font-size: 11px;")
        self._btn_mode = QPushButton(tr_text(lang, "countdown"))
        self._btn_mode.setFixedHeight(20)
        self._btn_mode.setStyleSheet(
            "QPushButton { background: #F0FDFA; color: #0F766E; border: 1px solid #99F6E4; border-radius: 4px; padding: 0 6px; font-size: 10px; }"
        )
        self._btn_mode.clicked.connect(self.toggle_mode)
        btn_x = QPushButton("✕")
        btn_x.setFixedSize(20, 20)
        btn_x.setStyleSheet("QPushButton { border: none; color: #EF4444; font-weight: bold; }")
        btn_x.clicked.connect(self.hide)
        hdr.addWidget(self._lbl_title)
        hdr.addStretch(1)
        hdr.addWidget(self._btn_mode)
        hdr.addWidget(btn_x)
        lay.addLayout(hdr)

        # Digital readout
        self._lbl_time = QLabel("05:00")
        self._lbl_time.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._lbl_time.setStyleSheet("color: #0F172A; font-size: 32px; font-weight: bold; font-family: monospace;")
        lay.addWidget(self._lbl_time)

        # Presets row
        pres = QHBoxLayout()
        pres.setSpacing(4)
        for label, secs in [("1 dk", 60), ("3 dk", 180), ("5 dk", 300), ("10 dk", 600), ("+1 dk", -1)]:
            b = QPushButton(label)
            b.setFixedHeight(22)
            b.setStyleSheet(
                "QPushButton { background: #F8FAFC; color: #334155; border: 1px solid #CBD5E1; border-radius: 4px; font-size: 10px; }"
                "QPushButton:hover { border-color: #0D9488; color: #0D9488; }"
            )
            if secs > 0:
                b.clicked.connect(lambda _=False, s=secs: self.set_countdown(s))
            else:
                b.clicked.connect(lambda _=False: self.add_minute())
            pres.addWidget(b)
        lay.addLayout(pres)

        # Controls row
        ctrl = QHBoxLayout()
        ctrl.setSpacing(6)
        self._btn_start = QPushButton(tr_text(lang, "start"))
        self._btn_start.setFixedHeight(26)
        self._btn_start.setStyleSheet(
            "QPushButton { background: #0D9488; color: #FFFFFF; border: none; border-radius: 5px; font-weight: bold; font-size: 11px; }"
            "QPushButton:hover { background: #0F766E; }"
        )
        self._btn_start.clicked.connect(self.toggle_running)

        self._btn_reset = QPushButton(tr_text(lang, "reset"))
        self._btn_reset.setFixedHeight(26)
        self._btn_reset.setStyleSheet(
            "QPushButton { background: #F1F5F9; color: #334155; border: 1px solid #CBD5E1; border-radius: 5px; font-size: 11px; }"
        )
        self._btn_reset.clicked.connect(self.reset)
        ctrl.addWidget(self._btn_start, 2)
        ctrl.addWidget(self._btn_reset, 1)
        lay.addLayout(ctrl)

    def set_language(self, lang: str) -> None:
        self._lang = lang
        self._lbl_title.setText(tr_text(lang, "timer_title"))
        self._btn_mode.setText(tr_text(lang, "countdown" if self._mode == "countdown" else "stopwatch"))
        self._btn_start.setText(tr_text(lang, "pause" if self._running else "start"))
        self._btn_reset.setText(tr_text(lang, "reset"))

    def set_countdown(self, seconds: int) -> None:
        self._mode = "countdown"
        self._remaining_sec = max(0, seconds)
        self._finished_flash = False
        self._btn_mode.setText(tr_text(self._lang, "countdown"))
        self._refresh_readout()

    def add_minute(self) -> None:
        self._mode = "countdown"
        self._remaining_sec += 60
        self._finished_flash = False
        self._refresh_readout()

    def toggle_mode(self) -> None:
        self._tick_timer.stop()
        self._running = False
        self._finished_flash = False
        self._mode = "stopwatch" if self._mode == "countdown" else "countdown"
        self._btn_mode.setText(tr_text(self._lang, self._mode))
        self._btn_start.setText(tr_text(self._lang, "start"))
        self._refresh_readout()

    def toggle_running(self) -> None:
        if self._running:
            self._running = False
            self._tick_timer.stop()
            self._btn_start.setText(tr_text(self._lang, "start"))
        else:
            if self._mode == "countdown" and self._remaining_sec <= 0:
                self._remaining_sec = 60
            self._running = True
            self._finished_flash = False
            self._tick_timer.start()
            self._btn_start.setText(tr_text(self._lang, "pause"))
            self._refresh_readout()

    def reset(self) -> None:
        self._tick_timer.stop()
        self._running = False
        self._finished_flash = False
        if self._mode == "countdown":
            self._remaining_sec = 300
        else:
            self._elapsed_sec = 0
        self._btn_start.setText(tr_text(self._lang, "start"))
        self._refresh_readout()

    def _on_tick(self) -> None:
        if self._mode == "countdown":
            if self._remaining_sec > 0:
                self._remaining_sec -= 1
            if self._remaining_sec <= 0:
                self._running = False
                self._tick_timer.stop()
                self._finished_flash = True
                self._btn_start.setText(tr_text(self._lang, "start"))
        else:
            self._elapsed_sec += 1
        self._refresh_readout()

    def _refresh_readout(self) -> None:
        val = self._remaining_sec if self._mode == "countdown" else self._elapsed_sec
        mins, secs = divmod(max(0, val), 60)
        self._lbl_time.setText(f"{mins:02d}:{secs:02d}")
        color = "#EF4444" if self._finished_flash else "#0F172A"
        self._lbl_time.setStyleSheet(f"color: {color}; font-size: 32px; font-weight: bold; font-family: monospace;")

    def mousePressEvent(self, ev) -> None:  # type: ignore[override]
        if ev.button() == Qt.MouseButton.LeftButton:
            self._drag_offset = ev.globalPosition() - QPointF(self.pos())

    def mouseMoveEvent(self, ev) -> None:  # type: ignore[override]
        if self._drag_offset is not None and (ev.buttons() & Qt.MouseButton.LeftButton):
            np = ev.globalPosition() - self._drag_offset
            self.move(int(round(np.x())), int(round(np.y())))

    def mouseReleaseEvent(self, ev) -> None:  # type: ignore[override]
        self._drag_offset = None


# ---------------------------------------------------------------------------
# 6. QR Share Dialog (LAN HTTP PDF Sharing)
# ---------------------------------------------------------------------------

class QrShareDialog(QWidget):
    """Displays live QR code for students to download board notes over local Wi-Fi."""

    def __init__(self, lang: str = "tr") -> None:
        super().__init__(None, overlay_window_flags(is_tool=True))
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedSize(316, 368)
        self._lang = lang
        self.server = BoardShareServer()

        root = QFrame(self)
        root.setObjectName("qrRoot")
        root.setGeometry(4, 4, 308, 360)
        root.setStyleSheet(
            "QFrame#qrRoot { background: #FFFFFF; border: 2px solid #0D9488; border-radius: 10px; }"
        )
        lay = QVBoxLayout(root)
        lay.setContentsMargins(14, 10, 14, 12)
        lay.setSpacing(8)

        hdr = QHBoxLayout()
        self._lbl_title = QLabel(tr_text(lang, "qr_title"))
        self._lbl_title.setStyleSheet("color: #0D9488; font-weight: bold; font-size: 13px;")
        btn_x = QPushButton("✕")
        btn_x.setFixedSize(22, 22)
        btn_x.setStyleSheet("QPushButton { border: none; color: #EF4444; font-weight: bold; }")
        btn_x.clicked.connect(self.stop_and_hide)
        hdr.addWidget(self._lbl_title)
        hdr.addStretch(1)
        hdr.addWidget(btn_x)
        lay.addLayout(hdr)

        self._lbl_qr = QLabel()
        self._lbl_qr.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._lbl_qr.setFixedHeight(220)
        lay.addWidget(self._lbl_qr)

        self._lbl_url = QLabel("")
        self._lbl_url.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._lbl_url.setStyleSheet(
            "color: #0F172A; background: #F0FDFA; border: 1px solid #99F6E4; border-radius: 5px; padding: 4px; font-weight: bold; font-size: 11px;"
        )
        lay.addWidget(self._lbl_url)

        self._lbl_hint = QLabel(tr_text(lang, "qr_hint"))
        self._lbl_hint.setWordWrap(True)
        self._lbl_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._lbl_hint.setStyleSheet("color: #475569; font-size: 10px;")
        lay.addWidget(self._lbl_hint)

    def start_sharing(self, pdf_bytes: bytes, page_pngs: List[bytes], work_area: QRect, lang: str = "tr") -> str:
        self._lang = lang
        self._lbl_title.setText(tr_text(lang, "qr_title"))
        self._lbl_hint.setText(tr_text(lang, "qr_hint"))
        url = self.server.start(pdf_bytes, page_pngs)
        pm = render_qr_pixmap(url, pixel_size=210)
        self._lbl_qr.setPixmap(pm)
        self._lbl_url.setText(url)
        x = work_area.left() + round((work_area.width() - self.width()) / 2.0)
        y = work_area.top() + round((work_area.height() - self.height()) / 2.0)
        self.move(x, y)
        self.show()
        self.raise_()
        return url

    def stop_and_hide(self) -> None:
        self.server.stop()
        self.hide()

    def hideEvent(self, ev) -> None:  # type: ignore[override]
        self.server.stop()
        super().hideEvent(ev)


# ---------------------------------------------------------------------------
# 7. Desktop Screen Snipping (Wayland grim + Qt X11 grabWindow)
# ---------------------------------------------------------------------------

def capture_desktop_pixmap() -> QPixmap:
    """Capture desktop screenshot cleanly on both Wayland (grim) and X11/Windows."""
    if os.environ.get("WAYLAND_DISPLAY") and shutil.which("grim"):
        fd, tmp = tempfile.mkstemp(suffix=".png", prefix="tk_snip_")
        os.close(fd)
        try:
            subprocess.run(["grim", tmp], check=True, timeout=5)
            pm = QPixmap(tmp)
            if not pm.isNull():
                return pm
        except Exception:
            pass
        finally:
            try:
                os.unlink(tmp)
            except OSError:
                pass
    screen = QApplication.primaryScreen()
    if screen is not None:
        return screen.grabWindow(0)
    return QPixmap()


class ScreenSnipOverlay(QWidget):
    """Fullscreen drag-to-crop overlay that saves the cropped question PNG."""

    snip_completed = pyqtSignal(str)  # saved PNG path
    snip_cancelled = pyqtSignal()

    def __init__(self) -> None:
        super().__init__(None, overlay_window_flags(is_tool=True))
        self._bg_pixmap: QPixmap = QPixmap()
        self._start: Optional[QPointF] = None
        self._end: Optional[QPointF] = None
        self.setCursor(Qt.CursorShape.CrossCursor)

    def start_snip(self, desktop_pm: QPixmap, geometry: QRect) -> None:
        self._bg_pixmap = desktop_pm
        self._start = None
        self._end = None
        self.setGeometry(geometry)
        self.show()
        self.raise_()
        self.activateWindow()

    def paintEvent(self, ev) -> None:  # type: ignore[override]
        p = QPainter(self)
        if not self._bg_pixmap.isNull():
            p.drawPixmap(self.rect(), self._bg_pixmap)
        p.fillRect(self.rect(), QColor(15, 23, 42, 115))
        if self._start is not None and self._end is not None:
            r = QRectF(self._start, self._end).normalized()
            if r.width() > 2 and r.height() > 2 and not self._bg_pixmap.isNull():
                # Compute source rect on original screenshot
                sx = self._bg_pixmap.width() / max(1.0, float(self.width()))
                sy = self._bg_pixmap.height() / max(1.0, float(self.height()))
                src = QRectF(r.x() * sx, r.y() * sy, r.width() * sx, r.height() * sy)
                p.drawPixmap(r, self._bg_pixmap, src)
                p.setPen(QPen(ACCENT, 2.5))
                p.drawRect(r)
        p.end()

    def mousePressEvent(self, ev) -> None:  # type: ignore[override]
        if ev.button() == Qt.MouseButton.RightButton:
            self.hide()
            self.snip_cancelled.emit()
            return
        if ev.button() == Qt.MouseButton.LeftButton:
            self._start = ev.position()
            self._end = ev.position()
            self.update()

    def mouseMoveEvent(self, ev) -> None:  # type: ignore[override]
        if self._start is not None:
            self._end = ev.position()
            self.update()

    def mouseReleaseEvent(self, ev) -> None:  # type: ignore[override]
        if self._start is None or self._end is None:
            self.hide()
            self.snip_cancelled.emit()
            return
        r = QRectF(self._start, self._end).normalized()
        self.hide()
        if r.width() < 12 or r.height() < 12 or self._bg_pixmap.isNull():
            self.snip_cancelled.emit()
            return
        sx = self._bg_pixmap.width() / max(1.0, float(self.width()))
        sy = self._bg_pixmap.height() / max(1.0, float(self.height()))
        crop_rect = QRect(int(r.x() * sx), int(r.y() * sy), max(1, int(r.width() * sx)), max(1, int(r.height() * sy)))
        cropped = self._bg_pixmap.copy(crop_rect)
        snip_dir = get_config_dir() / "snips"
        snip_dir.mkdir(parents=True, exist_ok=True)
        out = snip_dir / f"snip-{int(time.time() * 1000)}.png"
        cropped.save(str(out), "PNG")
        self.snip_completed.emit(str(out))

    def keyPressEvent(self, ev) -> None:  # type: ignore[override]
        if ev.key() == Qt.Key.Key_Escape:
            self.hide()
            self.snip_cancelled.emit()


# ---------------------------------------------------------------------------
# 8. Compact Floating Bottom Pages & Classroom Tools Dock
# ---------------------------------------------------------------------------

class BottomToolsDock(QWidget):
    """Sleek floating bottom-center dock for multi-page navigation & v2.0 classroom tools."""

    prev_page_clicked = pyqtSignal()
    next_page_clicked = pyqtSignal()
    add_page_clicked = pyqtSignal()
    delete_page_clicked = pyqtSignal()
    ruler_toggled = pyqtSignal()
    protractor_toggled = pyqtSignal()
    compass_toggled = pyqtSignal()
    smart_shape_toggled = pyqtSignal()
    laser_toggled = pyqtSignal()
    snip_clicked = pyqtSignal()
    timer_toggled = pyqtSignal()
    vector_paper_selected = pyqtSignal(str)
    custom_bg_requested = pyqtSignal()
    save_lesson_requested = pyqtSignal()
    open_lesson_requested = pyqtSignal()
    export_pdf_requested = pyqtSignal()
    export_png_requested = pyqtSignal()
    qr_share_clicked = pyqtSignal()

    def __init__(self, work_area: QRect, lang: str = "tr") -> None:
        super().__init__(None, overlay_window_flags(is_tool=True))
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self._lang = lang
        self._work_area = work_area

        self._frame = QFrame(self)
        self._frame.setObjectName("dockRoot")
        self._frame.setStyleSheet(
            "QFrame#dockRoot {"
            "  background-color: rgba(255, 255, 255, 245);"
            "  border: 2px solid #0D9488;"
            "  border-radius: 12px;"
            "}"
        )

        outer = QHBoxLayout(self)
        outer.setContentsMargins(4, 4, 4, 4)
        outer.addWidget(self._frame)

        lay = QHBoxLayout(self._frame)
        lay.setContentsMargins(8, 5, 8, 5)
        lay.setSpacing(4)

        def make_btn(text: str, checkable: bool = False, min_w: int = 0) -> QPushButton:
            b = QPushButton(text)
            b.setCheckable(checkable)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setFixedHeight(28)
            if min_w:
                b.setMinimumWidth(min_w)
            b.setStyleSheet(
                "QPushButton {"
                "  background: #F8FAFC; color: #1E293B; border: 1px solid #E2E8F0;"
                "  border-radius: 6px; padding: 0 7px; font-size: 11px; font-weight: 600;"
                "}"
                "QPushButton:hover { background: #F0FDFA; border-color: #0D9488; color: #0F766E; }"
                "QPushButton:checked { background: #0D9488; color: #FFFFFF; border-color: #0F766E; }"
            )
            return b

        def sep() -> QFrame:
            f = QFrame()
            f.setFixedSize(1, 20)
            f.setStyleSheet("background: #CBD5E1; border: none;")
            return f

        # Page navigation cluster
        self._btn_prev = make_btn("◀", min_w=26)
        self._btn_prev.clicked.connect(self.prev_page_clicked.emit)
        self._lbl_page = QLabel("1 / 1")
        self._lbl_page.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._lbl_page.setMinimumWidth(38)
        self._lbl_page.setStyleSheet("color: #0F172A; font-weight: bold; font-size: 11px;")
        self._btn_next = make_btn("▶", min_w=26)
        self._btn_next.clicked.connect(self.next_page_clicked.emit)
        self._btn_add = make_btn("+", min_w=26)
        self._btn_add.clicked.connect(self.add_page_clicked.emit)

        lay.addWidget(self._btn_prev)
        lay.addWidget(self._lbl_page)
        lay.addWidget(self._btn_next)
        lay.addWidget(self._btn_add)
        lay.addWidget(sep())

        # Interactive geometry & classroom tools
        self._btn_ruler = make_btn(tr_text(lang, "ruler"), checkable=True)
        self._btn_ruler.clicked.connect(self.ruler_toggled.emit)
        self._btn_protractor = make_btn(tr_text(lang, "protractor"), checkable=True)
        self._btn_protractor.clicked.connect(self.protractor_toggled.emit)
        self._btn_compass = make_btn(tr_text(lang, "compass"), checkable=True)
        self._btn_compass.clicked.connect(self.compass_toggled.emit)
        self._btn_smart = make_btn(tr_text(lang, "smart_shape"), checkable=True)
        self._btn_smart.clicked.connect(self.smart_shape_toggled.emit)
        self._btn_laser = make_btn(tr_text(lang, "laser"), checkable=True)
        self._btn_laser.clicked.connect(self.laser_toggled.emit)
        self._btn_snip = make_btn(tr_text(lang, "snip"))
        self._btn_snip.clicked.connect(self.snip_clicked.emit)
        self._btn_timer = make_btn(tr_text(lang, "timer"), checkable=True)
        self._btn_timer.clicked.connect(self.timer_toggled.emit)

        for b in (
            self._btn_ruler,
            self._btn_protractor,
            self._btn_compass,
            self._btn_smart,
            self._btn_laser,
            self._btn_snip,
            self._btn_timer,
        ):
            lay.addWidget(b)
        lay.addWidget(sep())

        # Vector Papers menu, Lesson/PDF menu, QR Share
        self._btn_papers = make_btn(tr_text(lang, "papers") + " ▾")
        self._btn_papers.clicked.connect(self._open_papers_menu)
        self._btn_lesson = make_btn(tr_text(lang, "lesson_pdf") + " ▾")
        self._btn_lesson.clicked.connect(self._open_lesson_menu)
        self._btn_qr = make_btn(tr_text(lang, "qr_share"))
        self._btn_qr.clicked.connect(self.qr_share_clicked.emit)

        lay.addWidget(self._btn_papers)
        lay.addWidget(self._btn_lesson)
        lay.addWidget(self._btn_qr)

        self.adjustSize()
        self.reposition(work_area)

    def reposition(self, work_area: QRect) -> None:
        self._work_area = work_area
        self.adjustSize()
        x = work_area.left() + round((work_area.width() - self.width()) / 2.0)
        y = work_area.top() + work_area.height() - self.height() - 10
        self.move(x, y)

    def set_language(self, lang: str) -> None:
        self._lang = lang
        self._btn_ruler.setText(tr_text(lang, "ruler"))
        self._btn_protractor.setText(tr_text(lang, "protractor"))
        self._btn_compass.setText(tr_text(lang, "compass"))
        self._btn_smart.setText(tr_text(lang, "smart_shape"))
        self._btn_laser.setText(tr_text(lang, "laser"))
        self._btn_snip.setText(tr_text(lang, "snip"))
        self._btn_timer.setText(tr_text(lang, "timer"))
        self._btn_papers.setText(tr_text(lang, "papers") + " ▾")
        self._btn_lesson.setText(tr_text(lang, "lesson_pdf") + " ▾")
        self._btn_qr.setText(tr_text(lang, "qr_share"))
        self.reposition(self._work_area)

    def sync_state(
        self,
        page_idx: int,
        page_count: int,
        ruler_on: bool,
        protractor_on: bool,
        compass_on: bool,
        smart_on: bool,
        laser_on: bool,
        timer_on: bool,
    ) -> None:
        self._lbl_page.setText(f"{page_idx + 1} / {page_count}")
        self._btn_prev.setEnabled(page_idx > 0)
        self._btn_next.setEnabled(page_idx < page_count - 1)
        self._btn_ruler.setChecked(ruler_on)
        self._btn_protractor.setChecked(protractor_on)
        self._btn_compass.setChecked(compass_on)
        self._btn_smart.setChecked(smart_on)
        self._btn_laser.setChecked(laser_on)
        self._btn_timer.setChecked(timer_on)

    def _open_papers_menu(self) -> None:
        menu = QMenu(self)
        menu.setStyleSheet(
            "QMenu { background: #FFFFFF; border: 1.5px solid #0D9488; padding: 4px; }"
            "QMenu::item { padding: 5px 14px; color: #1E293B; font-size: 11px; }"
            "QMenu::item:selected { background: #CCFBF1; color: #0F766E; }"
        )
        for pid, tr_lbl, en_lbl in VECTOR_PAPERS:
            lbl = tr_lbl if self._lang == "tr" else en_lbl
            act = menu.addAction(lbl)
            act.triggered.connect(lambda _=False, p=pid: self.vector_paper_selected.emit(p))
        menu.addSeparator()
        act_custom = menu.addAction(tr_text(self._lang, "custom_bg_img"))
        act_custom.triggered.connect(self.custom_bg_requested.emit)
        pos = self._btn_papers.mapToGlobal(QPointF(0, 0).toPoint())
        menu.exec(pos - QPointF(0, menu.sizeHint().height() + 4).toPoint())

    def _open_lesson_menu(self) -> None:
        menu = QMenu(self)
        menu.setStyleSheet(
            "QMenu { background: #FFFFFF; border: 1.5px solid #0D9488; padding: 4px; }"
            "QMenu::item { padding: 5px 14px; color: #1E293B; font-size: 11px; }"
            "QMenu::item:selected { background: #CCFBF1; color: #0F766E; }"
        )
        menu.addAction(tr_text(self._lang, "export_pdf")).triggered.connect(self.export_pdf_requested.emit)
        menu.addAction(tr_text(self._lang, "export_png")).triggered.connect(self.export_png_requested.emit)
        menu.addSeparator()
        menu.addAction(tr_text(self._lang, "save_lesson")).triggered.connect(self.save_lesson_requested.emit)
        menu.addAction(tr_text(self._lang, "open_lesson")).triggered.connect(self.open_lesson_requested.emit)
        menu.addSeparator()
        menu.addAction(tr_text(self._lang, "del_page")).triggered.connect(self.delete_page_clicked.emit)
        pos = self._btn_lesson.mapToGlobal(QPointF(0, 0).toPoint())
        menu.exec(pos - QPointF(0, menu.sizeHint().height() + 4).toPoint())

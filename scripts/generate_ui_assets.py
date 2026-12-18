"""100% original procedural UI icon, logo, and submenu generator for TahtaKalem.

Every UI PNG asset in tahta_kalem/assets/ui/ is mathematically rendered via PyQt6
QPainter vector primitives — zero third-party or copyrighted bitmaps.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Dict, Tuple

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QConicalGradient,
    QFont,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPolygonF,
)
from PyQt6.QtWidgets import QApplication

# Palette (TahtaKalem original teal + slate identity)
TEAL = QColor("#0D9488")
TEAL_DARK = QColor("#0F766E")
TEAL_LIGHT = QColor("#CCFBF1")
TEAL_SOFT = QColor("#F0FDFA")
SLATE = QColor("#0F172A")
SLATE_MID = QColor("#475569")
SLATE_LIGHT = QColor("#CBD5E1")
AMBER = QColor("#F59E0B")
CORAL = QColor("#EF4444")
WHITE = QColor("#FFFFFF")

COLOR_SELECTOR_GRID = [
    [(94, 124, 139), (136, 196, 64), (28, 230, 0), (246, 64, 44)],
    [(157, 157, 157), (204, 221, 30), (70, 175, 74), (235, 20, 96)],
    [(88, 89, 91), (255, 236, 22), (0, 150, 135), (156, 26, 177)],
    [(122, 85, 71), (255, 193, 0), (0, 187, 213), (96, 0, 128)],
    [(142, 86, 46), (255, 152, 0), (16, 147, 245), (102, 51, 185)],
    [(255, 85, 5), (230, 27, 27), (0, 77, 230), (61, 77, 183)],
]

MARKER_COLORS: Dict[str, Tuple[int, int, int]] = {
    "red": (239, 35, 35),
    "blue": (37, 99, 235),
    "green": (22, 163, 74),
    "orange": (249, 115, 22),
    "black": (24, 24, 27),
    "white": (250, 250, 250),
}

STYLO_COLORS: Dict[str, Tuple[int, int, int]] = {
    "red": (220, 38, 38),
    "blue": (29, 78, 216),
    "green": (21, 128, 61),
    "orange": (234, 88, 12),
    "black": (20, 20, 24),
    "white": (250, 250, 250),
}

HIGHLIGHT_COLORS: Dict[str, Tuple[int, int, int]] = {
    "red": (236, 72, 153),
    "blue": (6, 182, 212),
    "green": (74, 222, 128),
    "orange": (250, 204, 21),
    "yellow": (250, 204, 21),
    "black": (51, 65, 85),
    "white": (248, 250, 252),
}


def _new_img(w: int, h: int) -> QImage:
    img = QImage(w, h, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.transparent)
    return img


def _painter(img: QImage) -> QPainter:
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
    return p


def _draw_app_emblem(p: QPainter, rect: QRectF) -> None:
    """Draw original TahtaKalem rounded-board + glowing stylus + swoosh logo."""
    s = min(rect.width(), rect.height())
    cx, cy = rect.center().x(), rect.center().y()
    p.save()
    p.translate(cx - s / 2.0, cy - s / 2.0)
    sc = s / 256.0
    p.scale(sc, sc)

    # Outer rounded square in deep teal gradient
    grad = QLinearGradient(16, 16, 240, 240)
    grad.setColorAt(0.0, QColor("#14B8A6"))
    grad.setColorAt(0.55, QColor("#0D9488"))
    grad.setColorAt(1.0, QColor("#0F766E"))
    p.setPen(QPen(QColor("#115E59"), 5.0))
    p.setBrush(QBrush(grad))
    p.drawRoundedRect(QRectF(16, 16, 224, 224), 48, 48)

    # Inner whiteboard panel
    p.setPen(QPen(QColor(255, 255, 255, 210), 4.0))
    p.setBrush(QBrush(QColor("#F8FAFC")))
    p.drawRoundedRect(QRectF(42, 46, 172, 134), 22, 22)

    # Subtle bottom tray lip
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(QColor("#99F6E4")))
    p.drawRoundedRect(QRectF(66, 192, 124, 14), 7, 7)

    # Smooth drawn wave curve on the whiteboard
    wave = QPainterPath(QPointF(62, 148))
    wave.cubicTo(QPointF(88, 92), QPointF(122, 164), QPointF(158, 114))
    p.setPen(QPen(QColor("#0D9488"), 12.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(wave)

    # Diagonal amber/slate digital stylus writing on the board
    p.save()
    p.translate(158, 112)
    p.rotate(-42.0)
    # Stylus shadow
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(QColor(15, 23, 42, 55)))
    p.drawRoundedRect(QRectF(12, -13, 98, 28), 12, 12)
    # Stylus barrel
    bar_grad = QLinearGradient(0, -14, 0, 14)
    bar_grad.setColorAt(0.0, QColor("#FBBF24"))
    bar_grad.setColorAt(1.0, QColor("#D97706"))
    p.setPen(QPen(SLATE, 4.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(QBrush(bar_grad))
    p.drawRoundedRect(QRectF(16, -15, 92, 30), 10, 10)
    # Dark collar & nib tip
    p.setBrush(QBrush(SLATE))
    tip = QPolygonF([QPointF(-8, 0), QPointF(18, -14), QPointF(18, 14)])
    p.drawPolygon(tip)
    # Bright tip dot
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(WHITE))
    p.drawEllipse(QPointF(-2, 0), 3.5, 3.5)
    p.restore()

    p.restore()


def _draw_pen_glyph(
    p: QPainter,
    rect: QRectF,
    style: str,
    rgb: Tuple[int, int, int],
    colorful: bool = False,
    nopen: bool = False,
) -> None:
    """Draw a clean vector marker, calligraphy nib, or highlighter icon inside rect."""
    s = min(rect.width(), rect.height())
    cx, cy = rect.center().x(), rect.center().y()
    p.save()
    p.translate(cx, cy)
    sc = s / 42.0
    p.scale(sc, sc)

    if colorful:
        ring = QConicalGradient(0, 0, 0)
        ring.setColorAt(0.0, QColor("#EF4444"))
        ring.setColorAt(0.18, QColor("#F59E0B"))
        ring.setColorAt(0.36, QColor("#22C55E"))
        ring.setColorAt(0.55, QColor("#06B6D4"))
        ring.setColorAt(0.75, QColor("#6366F1"))
        ring.setColorAt(0.92, QColor("#EC4899"))
        ring.setColorAt(1.0, QColor("#EF4444"))
        p.setPen(QPen(QBrush(ring), 3.2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QPointF(0, 0), 15.5, 15.5)

    col = QColor(*rgb)
    is_white = (rgb[0] + rgb[1] + rgb[2]) > 690
    outline = SLATE if is_white else QColor("#1E293B")

    p.save()
    p.rotate(-45.0)
    if style == "marker":
        # Round-tip whiteboard marker
        p.setPen(QPen(outline, 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(QBrush(WHITE if not is_white else QColor("#F1F5F9")))
        p.drawRoundedRect(QRectF(-7, -5.0, 21, 10.0), 3.0, 3.0)
        # Colored cap band & tip
        p.setBrush(QBrush(col))
        p.drawRoundedRect(QRectF(4, -5.0, 10, 10.0), 2.5, 2.5)
        nose = QPolygonF([QPointF(-15.5, 0.0), QPointF(-7.0, -4.6), QPointF(-7.0, 4.6)])
        p.drawPolygon(nose)
        # Tip bead
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(col))
        p.drawEllipse(QPointF(-15.5, 0.0), 2.2, 2.2)
    elif style == "stylograph":
        # Sleek tapered calligraphy/fountain pen
        p.setPen(QPen(outline, 1.3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(QBrush(col))
        body = QPolygonF([
            QPointF(-4.5, -4.2),
            QPointF(14.5, -3.5),
            QPointF(16.0, 0.0),
            QPointF(14.5, 3.5),
            QPointF(-4.5, 4.2),
        ])
        p.drawPolygon(body)
        # Gold/metallic fountain nib
        p.setBrush(QBrush(QColor("#FDE68A") if not is_white else QColor("#CBD5E1")))
        nib = QPolygonF([
            QPointF(-16.0, 0.0),
            QPointF(-9.5, -3.8),
            QPointF(-4.5, -3.2),
            QPointF(-4.5, 3.2),
            QPointF(-9.5, 3.8),
        ])
        p.drawPolygon(nib)
        # Nib slit
        p.setPen(QPen(SLATE, 1.0))
        p.drawLine(QPointF(-15.0, 0.0), QPointF(-8.5, 0.0))
        p.drawEllipse(QPointF(-8.0, 0.0), 1.0, 1.0)
    else:
        # Chisel-tip highlighter
        p.setPen(QPen(outline, 1.35, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(QBrush(col))
        p.drawRoundedRect(QRectF(-5.5, -6.2, 19.5, 12.4), 2.5, 2.5)
        # Chisel grip
        p.setBrush(QBrush(QColor("#334155")))
        p.drawRect(QRectF(-9.5, -5.2, 4.2, 10.4))
        # Slanted chisel tip
        p.setBrush(QBrush(col))
        tip = QPolygonF([
            QPointF(-15.5, -2.5),
            QPointF(-12.5, -4.5),
            QPointF(-9.5, -4.5),
            QPointF(-9.5, 4.5),
            QPointF(-15.5, 2.5),
        ])
        p.drawPolygon(tip)
    p.restore()

    if nopen:
        p.setPen(QPen(CORAL, 2.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QPointF(0, 0), 14.0, 14.0)
        p.drawLine(QPointF(-9.8, -9.8), QPointF(9.8, 9.8))

    p.restore()


def _draw_hand_glyph(p: QPainter, rect: QRectF) -> None:
    """Clean pointer/touch hand cursor icon."""
    s = min(rect.width(), rect.height())
    cx, cy = rect.center().x(), rect.center().y()
    p.save()
    p.translate(cx, cy)
    p.scale(s / 42.0, s / 42.0)

    # Touch ripple ring
    p.setPen(QPen(TEAL, 1.6))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawArc(QRectF(-10.5, -17.5, 16, 16), 20 * 16, 180 * 16)

    # Crisp geometric pointing hand silhouette
    hand = QPainterPath()
    hand.moveTo(-2.5, -11.5)
    hand.lineTo(-2.5, 1.5)
    hand.lineTo(-7.5, -2.0)
    hand.quadTo(-10.5, -3.5, -11.5, -0.5)
    hand.quadTo(-12.0, 2.0, -9.0, 4.5)
    hand.lineTo(-3.0, 12.5)
    hand.quadTo(0.0, 16.0, 5.0, 16.0)
    hand.lineTo(8.5, 16.0)
    hand.quadTo(12.5, 16.0, 12.5, 11.0)
    hand.lineTo(12.5, 1.0)
    hand.quadTo(12.5, -2.0, 9.5, -2.0)
    hand.lineTo(8.5, -2.0)
    hand.quadTo(8.5, -4.5, 5.5, -4.5)
    hand.lineTo(4.5, -4.5)
    hand.quadTo(4.5, -6.5, 1.8, -6.5)
    hand.lineTo(1.8, -11.5)
    hand.quadTo(1.8, -14.5, -0.3, -14.5)
    hand.quadTo(-2.5, -14.5, -2.5, -11.5)
    hand.closeSubpath()

    p.setPen(QPen(SLATE, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(QBrush(WHITE))
    p.drawPath(hand)
    p.restore()


def _draw_eraser_glyph(p: QPainter, rect: QRectF, scale_factor: float = 1.0) -> None:
    """Clean two-tone angled whiteboard eraser icon."""
    s = min(rect.width(), rect.height()) * scale_factor
    cx, cy = rect.center().x(), rect.center().y()
    p.save()
    p.translate(cx, cy)
    p.scale(s / 42.0, s / 42.0)
    p.rotate(-28.0)

    # Back teal sleeve
    p.setPen(QPen(SLATE, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(QBrush(TEAL))
    p.drawRoundedRect(QRectF(-13, -7.5, 17, 15), 3.0, 3.0)
    # Front soft coral/white rubber tip
    p.setBrush(QBrush(QColor("#F8FAFC")))
    p.drawRoundedRect(QRectF(2, -7.5, 11, 15), 2.5, 2.5)
    # Subtle highlight
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(QColor(255, 255, 255, 90)))
    p.drawRoundedRect(QRectF(-11, -5.5, 13, 4), 1.5, 1.5)
    p.restore()


def _draw_shapes_glyph(p: QPainter, rect: QRectF) -> None:
    """Clean geometric shapes combo icon (circle + square + triangle)."""
    s = min(rect.width(), rect.height())
    cx, cy = rect.center().x(), rect.center().y()
    p.save()
    p.translate(cx, cy)
    p.scale(s / 42.0, s / 42.0)

    p.setPen(QPen(QColor("#0284C7"), 2.0))
    p.setBrush(QBrush(QColor(2, 132, 199, 35)))
    p.drawRect(QRectF(-14, -14, 15, 15))

    p.setPen(QPen(QColor("#16A34A"), 2.0))
    p.setBrush(QBrush(QColor(22, 163, 74, 40)))
    p.drawEllipse(QPointF(6.5, 5.5), 8.5, 8.5)

    tri = QPolygonF([QPointF(5.0, -14.5), QPointF(-4.5, 4.0), QPointF(14.5, 4.0)])
    p.setPen(QPen(QColor("#EA580C"), 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(QBrush(QColor(234, 88, 12, 45)))
    p.drawPolygon(tri)
    p.restore()


def _draw_settings_glyph(p: QPainter, rect: QRectF) -> None:
    """Crisp gear icon."""
    s = min(rect.width(), rect.height())
    cx, cy = rect.center().x(), rect.center().y()
    p.save()
    p.translate(cx, cy)
    p.scale(s / 21.0, s / 21.0)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(TEAL))
    for i in range(8):
        p.save()
        p.rotate(i * 45.0)
        p.drawRoundedRect(QRectF(-1.7, -9.2, 3.4, 4.2), 1.0, 1.0)
        p.restore()
    p.drawEllipse(QPointF(0, 0), 6.4, 6.4)
    p.setBrush(QBrush(WHITE))
    p.drawEllipse(QPointF(0, 0), 3.0, 3.0)
    p.restore()


def _draw_close_glyph(p: QPainter, rect: QRectF) -> None:
    s = min(rect.width(), rect.height())
    cx, cy = rect.center().x(), rect.center().y()
    p.save()
    p.translate(cx, cy)
    p.scale(s / 21.0, s / 21.0)
    p.setPen(QPen(CORAL, 2.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawLine(QPointF(-5.5, -5.5), QPointF(5.5, 5.5))
    p.drawLine(QPointF(5.5, -5.5), QPointF(-5.5, 5.5))
    p.restore()


def _draw_undo_redo_glyph(p: QPainter, rect: QRectF, redo: bool = False, grayed: bool = False) -> None:
    s = min(rect.width(), rect.height())
    cx, cy = rect.center().x(), rect.center().y()
    p.save()
    p.translate(cx, cy)
    p.scale(s / 36.0, s / 36.0)
    if redo:
        p.scale(-1.0, 1.0)
    col = QColor("#CBD5E1") if grayed else TEAL
    p.setPen(QPen(col, 3.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(Qt.BrushStyle.NoBrush)
    path = QPainterPath(QPointF(-8.5, -2.5))
    path.cubicTo(QPointF(-2.0, -9.5), QPointF(10.5, -7.0), QPointF(10.0, 3.5))
    path.cubicTo(QPointF(9.5, 9.5), QPointF(2.5, 11.5), QPointF(-3.0, 10.5))
    p.drawPath(path)
    # Arrowhead
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(col))
    head = QPolygonF([QPointF(-13.5, -1.5), QPointF(-5.0, -8.5), QPointF(-5.5, 2.5)])
    p.drawPolygon(head)
    p.restore()


def _draw_curtain_glyph(p: QPainter, rect: QRectF) -> None:
    """Whiteboard/curtain spotlight icon."""
    s = min(rect.width(), rect.height())
    cx, cy = rect.center().x(), rect.center().y()
    p.save()
    p.translate(cx, cy)
    p.scale(s / 36.0, s / 36.0)
    p.setPen(QPen(SLATE_MID, 1.8))
    p.setBrush(QBrush(WHITE))
    p.drawRoundedRect(QRectF(-12, -10, 24, 18), 2.5, 2.5)
    # Spotlight dashed cutout
    p.setPen(QPen(TEAL, 1.5, Qt.PenStyle.DashLine))
    p.setBrush(QBrush(TEAL_LIGHT))
    p.drawRect(QRectF(-6.5, -5.5, 13, 9))
    # Stand legs
    p.setPen(QPen(SLATE_MID, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawLine(QPointF(-6, 8), QPointF(-9, 13))
    p.drawLine(QPointF(6, 8), QPointF(9, 13))
    p.restore()


def _draw_single_shape_glyph(p: QPainter, rect: QRectF, shape_name: str) -> None:
    s = min(rect.width(), rect.height())
    cx, cy = rect.center().x(), rect.center().y()
    p.save()
    p.translate(cx, cy)
    p.scale(s / 36.0, s / 36.0)
    p.setPen(QPen(SLATE, 2.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(Qt.BrushStyle.NoBrush)

    if shape_name == "line":
        p.drawLine(QPointF(-11, 9), QPointF(11, -9))
    elif shape_name == "dashline":
        p.setPen(QPen(SLATE, 2.4, Qt.PenStyle.DashLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(-11, 9), QPointF(11, -9))
    elif shape_name == "arrow":
        p.drawLine(QPointF(-11, 9), QPointF(9, -7))
        p.drawLine(QPointF(2, -9), QPointF(10.5, -8.5))
        p.drawLine(QPointF(8.5, 0), QPointF(10.5, -8.5))
    elif shape_name == "rectangle":
        p.setBrush(QBrush(QColor(13, 148, 136, 30)))
        p.drawRect(QRectF(-11, -8, 22, 16))
    elif shape_name == "ellipse":
        p.setBrush(QBrush(QColor(13, 148, 136, 30)))
        p.drawEllipse(QPointF(0, 0), 11.5, 8.5)
    elif shape_name == "triangle":
        p.setBrush(QBrush(QColor(13, 148, 136, 30)))
        p.drawPolygon(QPolygonF([QPointF(0, -10.5), QPointF(-11.5, 9.5), QPointF(11.5, 9.5)]))
    elif shape_name == "library":
        # Image picture frame
        p.setPen(QPen(TEAL_DARK, 1.8))
        p.setBrush(QBrush(TEAL_SOFT))
        p.drawRoundedRect(QRectF(-12, -9.5, 24, 19), 2.5, 2.5)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(AMBER))
        p.drawEllipse(QPointF(-5.5, -3.5), 2.6, 2.6)
        p.setBrush(QBrush(TEAL))
        p.drawPolygon(QPolygonF([QPointF(-10, 8), QPointF(-2, -1), QPointF(4, 5), QPointF(8, 1), QPointF(10, 8)]))
    elif shape_name == "background":
        # Grid notebook page
        p.setPen(QPen(TEAL_DARK, 1.8))
        p.setBrush(QBrush(WHITE))
        p.drawRoundedRect(QRectF(-10.5, -11.5, 21, 23), 2.0, 2.0)
        p.setPen(QPen(QColor("#94A3B8"), 1.0))
        for gx in (-5, 0, 5):
            p.drawLine(QPointF(gx, -10), QPointF(gx, 10))
        for gy in (-5, 0, 5):
            p.drawLine(QPointF(-9, gy), QPointF(9, gy))
    p.restore()


def _draw_submenu_shell(p: QPainter, w: int, h: int, is_left: bool, notch_y: float = 34.0) -> None:
    """Draw a clean rounded popup panel with a directional pointer notch matching exact hitboxes."""
    # Hitboxes live in x=16..w-16, y=10..h-10
    box_l = 12.0 if not is_left else 8.0
    box_r = float(w - 8) if not is_left else float(w - 12)
    box_t = 6.0
    box_b = float(h - 6)

    # Soft shadow
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(QColor(15, 23, 42, 34)))
    p.drawRoundedRect(QRectF(box_l + 2, box_t + 3, box_r - box_l, box_b - box_t), 8, 8)

    # Main white card with crisp teal border
    p.setPen(QPen(TEAL, 1.8))
    p.setBrush(QBrush(WHITE))
    p.drawRoundedRect(QRectF(box_l, box_t, box_r - box_l, box_b - box_t), 8, 8)

    # Directional pointer triangle
    if not is_left:
        tri = QPolygonF([QPointF(4.0, notch_y), QPointF(box_l + 1.0, notch_y - 6.0), QPointF(box_l + 1.0, notch_y + 6.0)])
    else:
        tri = QPolygonF([QPointF(w - 4.0, notch_y), QPointF(box_r - 1.0, notch_y - 6.0), QPointF(box_r - 1.0, notch_y + 6.0)])
    p.setPen(QPen(TEAL, 1.6))
    p.setBrush(QBrush(WHITE))
    p.drawPolygon(tri)
    # Clean interior bridge over triangle seam
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(WHITE))
    if not is_left:
        p.drawRect(QRectF(box_l, notch_y - 5.0, 3.0, 10.0))
    else:
        p.drawRect(QRectF(box_r - 3.0, notch_y - 5.0, 3.0, 10.0))


def generate_all_ui_assets(out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. Multi-size app logos (tahta-kalem.png + 16..256)
    hi = _new_img(512, 512)
    p = _painter(hi)
    _draw_app_emblem(p, QRectF(24, 24, 464, 464))
    p.end()
    hi.scaled(256, 256, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation).save(
        str(out_dir / "tahta-kalem.png")
    )
    for sz in (16, 24, 32, 48, 64, 128, 256):
        hi.scaled(sz, sz, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation).save(
            str(out_dir / f"tahta-kalem-{sz}.png")
        )

    # 2. Wide Settings Logo (243x57)
    img = _new_img(243, 57)
    p = _painter(img)
    _draw_app_emblem(p, QRectF(4, 4, 49, 49))
    f1 = QFont("Sans Serif", 17, QFont.Weight.Bold)
    p.setFont(f1)
    p.setPen(SLATE)
    p.drawText(QRectF(62, 4, 92, 34), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, "Tahta")
    p.setPen(TEAL)
    p.drawText(QRectF(132, 4, 106, 34), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, "Kalem")
    f2 = QFont("Sans Serif", 8)
    p.setFont(f2)
    p.setPen(SLATE_MID)
    p.drawText(QRectF(63, 35, 175, 18), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, "Açık Kaynak Tahta Kalemi")
    p.end()
    img.save(str(out_dir / "tahtakalem_logo_wide.png"))

    # 3. Titlebar (42x30)
    img = _new_img(42, 30)
    p = _painter(img)
    grad = QLinearGradient(0, 0, 0, 30)
    grad.setColorAt(0.0, QColor("#14B8A6"))
    grad.setColorAt(1.0, QColor("#0F766E"))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(grad))
    p.drawRect(0, 0, 42, 30)
    # Drag grip dots at top
    p.setBrush(QBrush(QColor(255, 255, 255, 170)))
    for gx in (13, 21, 29):
        p.drawEllipse(QPointF(gx, 6.0), 1.4, 1.4)
    # Crisp "TK" monogram
    ft = QFont("Sans Serif", 10, QFont.Weight.Bold)
    p.setFont(ft)
    p.setPen(WHITE)
    p.drawText(QRectF(0, 9, 42, 20), Qt.AlignmentFlag.AlignCenter, "TK")
    p.end()
    img.save(str(out_dir / "titlebar.png"))

    # 4. Splash screen (140x160)
    img = _new_img(140, 160)
    p = _painter(img)
    p.setPen(QPen(TEAL, 2.0))
    p.setBrush(QBrush(WHITE))
    p.drawRoundedRect(QRectF(3, 3, 134, 154), 18, 18)
    _draw_app_emblem(p, QRectF(22, 16, 96, 96))
    fs = QFont("Sans Serif", 11, QFont.Weight.Bold)
    p.setFont(fs)
    p.setPen(SLATE)
    p.drawText(QRectF(8, 118, 124, 24), Qt.AlignmentFlag.AlignCenter, "TahtaKalem")
    p.end()
    img.save(str(out_dir / "splashscreen1.png"))

    # 5. Core toolbar icons (42x42 & 21x21 & 20x16)
    for fname, fn in [
        ("hand.png", _draw_hand_glyph),
        ("eraser.png", _draw_eraser_glyph),
        ("shapes.png", _draw_shapes_glyph),
    ]:
        im = _new_img(42, 42)
        p = _painter(im)
        fn(p, QRectF(2, 2, 38, 38))
        p.end()
        im.save(str(out_dir / fname))

    im = _new_img(42, 42)
    p = _painter(im)
    _draw_pen_glyph(p, QRectF(2, 2, 38, 38), "stylograph", STYLO_COLORS["blue"])
    p.end()
    im.save(str(out_dir / "pen.png"))

    im = _new_img(42, 42)
    p = _painter(im)
    _draw_pen_glyph(p, QRectF(2, 2, 38, 38), "highlighter", HIGHLIGHT_COLORS["yellow"])
    p.end()
    im.save(str(out_dir / "highlighter.png"))

    im = _new_img(21, 21)
    p = _painter(im)
    _draw_settings_glyph(p, QRectF(1, 1, 19, 19))
    p.end()
    im.save(str(out_dir / "settings.png"))

    im = _new_img(21, 21)
    p = _painter(im)
    _draw_close_glyph(p, QRectF(1, 1, 19, 19))
    p.end()
    im.save(str(out_dir / "close.png"))

    # Tick badge (20x16)
    im = _new_img(20, 16)
    p = _painter(im)
    p.setPen(QPen(WHITE, 4.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.drawLine(QPointF(3.5, 8.5), QPointF(8.0, 13.0))
    p.drawLine(QPointF(8.0, 13.0), QPointF(16.5, 3.5))
    p.setPen(QPen(TEAL, 2.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.drawLine(QPointF(3.5, 8.5), QPointF(8.0, 13.0))
    p.drawLine(QPointF(8.0, 13.0), QPointF(16.5, 3.5))
    p.end()
    im.save(str(out_dir / "tick.png"))

    # 6. All 24 Pen icons + 24 Fav Pen icons
    style_maps = [
        ("marker", MARKER_COLORS),
        ("stylograph", STYLO_COLORS),
        ("highlighter", HIGHLIGHT_COLORS),
    ]
    for sname, cmap in style_maps:
        for cname in ("red", "blue", "green", "orange", "black", "white"):
            im = _new_img(42, 42)
            p = _painter(im)
            _draw_pen_glyph(p, QRectF(2, 2, 38, 38), sname, cmap[cname])
            p.end()
            im.save(str(out_dir / f"{sname}{cname}.png"))
            fav_c = "yellow" if (sname == "highlighter" and cname == "orange") else cname
            im.save(str(out_dir / f"fav{sname}{fav_c}.png"))

        # Colorful
        im = _new_img(42, 42)
        p = _painter(im)
        _draw_pen_glyph(p, QRectF(2, 2, 38, 38), sname, (13, 148, 136), colorful=True)
        p.end()
        im.save(str(out_dir / f"{sname}colorful.png"))
        im.save(str(out_dir / f"fav{sname}colorful.png"))

        # NoPen
        im = _new_img(42, 42)
        p = _painter(im)
        _draw_pen_glyph(p, QRectF(2, 2, 38, 38), sname, (148, 163, 184), nopen=True)
        p.end()
        im.save(str(out_dir / f"{sname}nopen.png"))
        im.save(str(out_dir / f"fav{sname}nopen.png"))

    # 7. Remaining Favorite icons (Size1..6, Undo/Redo, Grayed Undo/Redo, Curtain, Eraser1..4, Shapes, Library, Background)
    for idx, radius in [(1, 2.2), (2, 3.6), (3, 5.2), (4, 7.2), (5, 9.6), (6, 12.2)]:
        im = _new_img(42, 42)
        p = _painter(im)
        p.setPen(QPen(TEAL, 1.2))
        p.setBrush(QBrush(SLATE))
        p.drawEllipse(QPointF(21, 21), radius, radius)
        p.end()
        im.save(str(out_dir / f"favsize{idx}.png"))

    for fname, redo, grayed in [
        ("favundo.png", False, False),
        ("favredo.png", True, False),
        ("favgrayedundo.png", False, True),
        ("favgrayedredo.png", True, True),
    ]:
        im = _new_img(42, 42)
        p = _painter(im)
        _draw_undo_redo_glyph(p, QRectF(3, 3, 36, 36), redo=redo, grayed=grayed)
        p.end()
        im.save(str(out_dir / fname))

    for fname, redo in [("grayedundo.png", False), ("grayedredo.png", True)]:
        im = _new_img(45, 33)
        p = _painter(im)
        p.fillRect(0, 0, 45, 33, WHITE)
        _draw_undo_redo_glyph(p, QRectF(7, 1, 31, 31), redo=redo, grayed=True)
        p.end()
        im.save(str(out_dir / fname))

    im = _new_img(42, 42)
    p = _painter(im)
    _draw_curtain_glyph(p, QRectF(3, 3, 36, 36))
    p.end()
    im.save(str(out_dir / "favcurtain.png"))

    for idx, sc in [(1, 0.58), (2, 0.72), (3, 0.86), (4, 1.0)]:
        im = _new_img(42, 42)
        p = _painter(im)
        _draw_eraser_glyph(p, QRectF(2, 2, 38, 38), scale_factor=sc)
        p.end()
        im.save(str(out_dir / f"faveraser{idx}.png"))

    for sname in ("line", "dashline", "arrow", "rectangle", "ellipse", "triangle", "library", "background"):
        im = _new_img(42, 42)
        p = _painter(im)
        _draw_single_shape_glyph(p, QRectF(3, 3, 36, 36), sname)
        p.end()
        im.save(str(out_dir / f"fav{sname}.png"))

    # 8. Gesture icons (63x63)
    im = _new_img(63, 63)
    p = _painter(im)
    _draw_eraser_glyph(p, QRectF(6, 6, 51, 51))
    p.end()
    im.save(str(out_dir / "gestureeraser.png"))

    for sname, cmap in style_maps:
        for cname in ("red", "blue", "green", "black", "yellow"):
            if cname not in cmap:
                continue
            im = _new_img(63, 63)
            p = _painter(im)
            _draw_pen_glyph(p, QRectF(6, 6, 51, 51), sname, cmap[cname])
            p.end()
            im.save(str(out_dir / f"gesture{sname}{cname}.png"))

    # 9. Size selection rings (exact SIZE_RING_GEOMETRY dimensions)
    for idx, (rw, rh) in [(1, (15, 15)), (2, (18, 17)), (3, (20, 20)), (4, (25, 23)), (5, (27, 26)), (6, (30, 28))]:
        im = _new_img(rw, rh)
        p = _painter(im)
        p.setPen(QPen(TEAL, 2.0))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QRectF(1.5, 1.5, rw - 3.0, rh - 3.0))
        p.end()
        im.save(str(out_dir / f"size{idx}selection.png"))

    # 10. Pen Submenus (169x147) — exact alignment with handle_left_click hitboxes!
    size_centers = [(23.5, 120.5, 2.0), (41.0, 120.5, 3.2), (60.0, 120.0, 4.6), (82.5, 119.5, 6.2), (107.5, 119.0, 8.2), (136.0, 119.0, 10.2)]
    for style_idx, (sname, cmap) in enumerate(style_maps):
        for side, is_left in [("right", False), ("left", True)]:
            im = _new_img(169, 147)
            p = _painter(im)
            _draw_submenu_shell(p, 169, 147, is_left, notch_y=40.0)

            # Top 3 style tabs (y=10..32): Marker (16..65), Stylograph (65..106), Highlighter (106..152)
            tabs = [(16, 48, "marker"), (65, 41, "stylograph"), (107, 45, "highlighter")]
            for ti, (tx, tw, ts) in enumerate(tabs):
                active = ti == style_idx
                p.setPen(QPen(TEAL if active else SLATE_LIGHT, 1.2))
                p.setBrush(QBrush(TEAL_LIGHT if active else QColor("#F8FAFC")))
                p.drawRoundedRect(QRectF(tx, 10, tw - 2, 21), 4, 4)
                _draw_pen_glyph(p, QRectF(tx + tw / 2 - 11, 10.5, 20, 20), ts, TEAL.getRgb()[:3] if active else (71, 85, 105))

            # Divider line below tabs
            p.setPen(QPen(SLATE_LIGHT, 1.0))
            p.drawLine(QPointF(16, 33), QPointF(153, 33))

            # Row 1 colors (y=32..69): x = 16..50, 50..84, 84..118, 118..152
            r1 = [("red", 16), ("blue", 50), ("green", 84), ("orange", 118)]
            for cname, cx0 in r1:
                _draw_pen_glyph(p, QRectF(cx0 + 2, 35, 30, 30), sname, cmap[cname])

            # Row 2 colors (y=69..105): black, white, colorful, nopen
            _draw_pen_glyph(p, QRectF(18, 72, 30, 30), sname, cmap["black"])
            _draw_pen_glyph(p, QRectF(52, 72, 30, 30), sname, cmap["white"])
            _draw_pen_glyph(p, QRectF(86, 72, 30, 30), sname, (13, 148, 136), colorful=True)
            _draw_pen_glyph(p, QRectF(120, 72, 30, 30), sname, (148, 163, 184), nopen=True)

            # Divider above sizes
            p.setPen(QPen(SLATE_LIGHT, 1.0))
            p.drawLine(QPointF(16, 105), QPointF(153, 105))

            # 6 Size dots (y=105..137)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(SLATE))
            for sx, sy, sr in size_centers:
                p.drawEllipse(QPointF(sx, sy), sr, sr)

            p.end()
            im.save(str(out_dir / f"submenu{sname}{side}.png"))

    # 11. ColorSelector Cartela (165x222) — exact alignment with COLOR_SELECTOR_COLS / ROWS!
    im = _new_img(165, 222)
    p = _painter(im)
    _draw_submenu_shell(p, 165, 222, False, notch_y=86.0)
    col_bounds = [(23, 53), (53, 83), (83, 113), (113, 143)]
    row_bounds = [(16, 51), (51, 81), (81, 111), (111, 141), (141, 171), (171, 205)]
    for ri, (y0, y1) in enumerate(row_bounds):
        for ci, (x0, x1) in enumerate(col_bounds):
            rgb = COLOR_SELECTOR_GRID[ri][ci]
            p.setPen(QPen(QColor(15, 23, 42, 45), 1.0))
            p.setBrush(QBrush(QColor(*rgb)))
            p.drawRoundedRect(QRectF(x0 + 3, y0 + 3, (x1 - x0) - 6, (y1 - y0) - 6), 5, 5)
    p.end()
    im.save(str(out_dir / "colorselector.png"))

    # 12. Eraser Submenu (169x98) — exact hitboxes: y=12..48 (Undo, Redo, Curtain), y=48..86 (Eraser 1..4)
    for side, is_left in [("right", False), ("left", True)]:
        im = _new_img(169, 98)
        p = _painter(im)
        _draw_submenu_shell(p, 169, 98, is_left, notch_y=36.0)
        _draw_undo_redo_glyph(p, QRectF(23, 14, 34, 32), redo=False, grayed=False)
        _draw_undo_redo_glyph(p, QRectF(70, 14, 34, 32), redo=True, grayed=False)
        _draw_curtain_glyph(p, QRectF(115, 14, 34, 32))
        p.setPen(QPen(SLATE_LIGHT, 1.0))
        p.drawLine(QPointF(16, 48), QPointF(153, 48))
        for (x0, x1, sc) in [(16, 47, 0.52), (47, 76, 0.68), (76, 111, 0.84), (111, 153, 1.0)]:
            _draw_eraser_glyph(p, QRectF(x0 + 2, 51, (x1 - x0) - 4, 34), scale_factor=sc)
        p.end()
        im.save(str(out_dir / f"submenueraser{side}.png"))

    # 13. Shape Submenu (169x129) — exact hitboxes!
    for side, is_left in [("right", False), ("left", True)]:
        im = _new_img(169, 129)
        p = _painter(im)
        _draw_submenu_shell(p, 169, 129, is_left, notch_y=40.0)
        # Row 1: y=12..43 (Line, DashLine, Arrow)
        _draw_single_shape_glyph(p, QRectF(24, 13, 32, 28), "line")
        _draw_single_shape_glyph(p, QRectF(70, 13, 32, 28), "dashline")
        _draw_single_shape_glyph(p, QRectF(114, 13, 32, 28), "arrow")
        # Row 2: y=43..79 (Rectangle, Ellipse, Triangle)
        _draw_single_shape_glyph(p, QRectF(24, 46, 32, 30), "rectangle")
        _draw_single_shape_glyph(p, QRectF(70, 46, 32, 30), "ellipse")
        _draw_single_shape_glyph(p, QRectF(114, 46, 32, 30), "triangle")
        p.setPen(QPen(SLATE_LIGHT, 1.0))
        p.drawLine(QPointF(16, 80), QPointF(153, 80))
        # Row 3: y=79..117 (Library 16..84, Background 84..153)
        _draw_single_shape_glyph(p, QRectF(33, 83, 34, 32), "library")
        _draw_single_shape_glyph(p, QRectF(101, 83, 34, 32), "background")
        p.end()
        im.save(str(out_dir / f"submenushape{side}.png"))

    # 14. Close Confirmation Submenu (124x78) — button at 30..93, 27..51
    for side, is_left in [("right", False), ("left", True)]:
        im = _new_img(124, 78)
        p = _painter(im)
        _draw_submenu_shell(p, 124, 78, is_left, notch_y=39.0)
        p.setPen(QPen(CORAL, 1.5))
        p.setBrush(QBrush(QColor("#FEF2F2")))
        p.drawRoundedRect(QRectF(28, 25, 68, 28), 6, 6)
        fc = QFont("Sans Serif", 9, QFont.Weight.Bold)
        p.setFont(fc)
        p.setPen(CORAL)
        p.drawText(QRectF(28, 25, 68, 28), Qt.AlignmentFlag.AlignCenter, "Kapat")
        p.end()
        im.save(str(out_dir / f"submenuclose{side}.png"))

    # 15. Side Arrows (40x43)
    for fname, flip in [("sidearrowleft.png", False), ("sidearrowright.png", True)]:
        im = _new_img(40, 43)
        p = _painter(im)
        p.translate(20, 21.5)
        if flip:
            p.scale(-1.0, 1.0)
        tri = QPolygonF([QPointF(-12, 0), QPointF(10, -14), QPointF(10, 14)])
        p.setPen(QPen(TEAL_DARK, 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(QBrush(QColor(13, 148, 136, 175)))
        p.drawPolygon(tri)
        p.end()
        im.save(str(out_dir / fname))

    # 16. Library Resize & Rotate handles (50x50)
    im = _new_img(50, 50)
    p = _painter(im)
    p.setPen(QPen(TEAL_DARK, 2.0))
    p.setBrush(QBrush(QColor(255, 255, 255, 235)))
    p.drawEllipse(QPointF(25, 25), 18, 18)
    p.setPen(QPen(TEAL, 2.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.drawLine(QPointF(17, 17), QPointF(33, 33))
    p.drawLine(QPointF(17, 17), QPointF(24, 17))
    p.drawLine(QPointF(17, 17), QPointF(17, 24))
    p.drawLine(QPointF(33, 33), QPointF(26, 33))
    p.drawLine(QPointF(33, 33), QPointF(33, 26))
    p.end()
    im.save(str(out_dir / "resizeicon.png"))

    im = _new_img(50, 50)
    p = _painter(im)
    p.setPen(QPen(TEAL_DARK, 2.0))
    p.setBrush(QBrush(QColor(255, 255, 255, 235)))
    p.drawEllipse(QPointF(25, 25), 18, 18)
    p.setPen(QPen(TEAL, 2.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawArc(QRectF(15, 15, 20, 20), 40 * 16, 260 * 16)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(TEAL))
    p.drawPolygon(QPolygonF([QPointF(34, 16), QPointF(35, 24), QPointF(27, 21)]))
    p.end()
    im.save(str(out_dir / "rotateicon.png"))

    # 17. Mini main menu (7x32) for Settings Starting Position preview
    im = _new_img(7, 32)
    p = _painter(im)
    p.setPen(QPen(TEAL, 1.0))
    p.setBrush(QBrush(WHITE))
    p.drawRoundedRect(QRectF(0.5, 0.5, 6, 31), 1.5, 1.5)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(TEAL))
    p.drawRect(1, 1, 5, 5)
    p.end()
    im.save(str(out_dir / "minimainmenu.png"))

    # 18. Settings Gesture Preview assets (63x58 ellipse + 60x75 2-finger hand)
    im = _new_img(63, 58)
    p = _painter(im)
    cx, cy, rad = 31.5, 29.0, 25.0
    p.setPen(QPen(TEAL, 1.5))
    p.setBrush(QBrush(QColor(240, 253, 250)))
    p.drawEllipse(QPointF(cx, cy), rad, rad)
    # Bottom blue/teal eraser wedge highlighted
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(QColor(13, 148, 136, 150)))
    p.drawPie(QRectF(cx - rad, cy - rad, rad * 2, rad * 2), 225 * 16, 90 * 16)
    # Quadrant dots
    p.setBrush(QBrush(CORAL))
    p.drawEllipse(QPointF(14, 29), 3.5, 3.5)
    p.setBrush(QBrush(SLATE))
    p.drawEllipse(QPointF(31.5, 12), 3.5, 3.5)
    p.setBrush(QBrush(QColor("#2563EB")))
    p.drawEllipse(QPointF(49, 29), 3.5, 3.5)
    p.setBrush(QBrush(AMBER))
    p.drawEllipse(QPointF(cx, cy), 4.5, 4.5)
    p.end()
    im.save(str(out_dir / "settingsgestureellipse.png"))

    im = _new_img(60, 75)
    p = _painter(im)
    # Two down-arrows indicating swipe
    p.setPen(QPen(TEAL, 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    for ax in (22, 34):
        p.drawLine(QPointF(ax, 6), QPointF(ax, 17))
        p.drawLine(QPointF(ax - 3, 14), QPointF(ax, 17.5))
        p.drawLine(QPointF(ax + 3, 14), QPointF(ax, 17.5))
    # Two-finger touch circles
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(QColor(13, 148, 136, 95)))
    p.drawEllipse(QPointF(22, 26), 6.0, 6.0)
    p.drawEllipse(QPointF(34, 26), 6.0, 6.0)
    # Minimal 2-finger hand outline
    p.setPen(QPen(SLATE_MID, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(QBrush(WHITE))
    p.drawRoundedRect(QRectF(18.5, 24, 7, 22), 3.5, 3.5)
    p.drawRoundedRect(QRectF(30.5, 24, 7, 22), 3.5, 3.5)
    p.drawRoundedRect(QRectF(16, 40, 26, 24), 8, 8)
    p.end()
    im.save(str(out_dir / "settingsgesturehand2finger.png"))


if __name__ == "__main__":
    app = QApplication([])
    root = Path(__file__).resolve().parent.parent
    out = root / "tahta_kalem" / "assets" / "ui"
    generate_all_ui_assets(out)
    pngs = list(out.glob("*.png"))
    print(f"Generated {len(pngs)} original UI assets in {out}")

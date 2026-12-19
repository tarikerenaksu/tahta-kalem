"""Resolution-independent 4K procedural classroom background papers for TahtaKalem.

Renders crisp vector grids, lines, handwriting guides, coordinate axes,
isometric dots, music staves, and chalkboard surfaces at any resolution
(screen or PDF export) with zero bitmap pixelation.
"""

from __future__ import annotations

import math
from typing import Dict, List, Tuple

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QBrush, QColor, QFont, QPainter, QPen, QPolygonF

# Ordered list of (paper_id, Turkish label, English label)
VECTOR_PAPERS: List[Tuple[str, str, str]] = [
    ("none", "Şeffaf (Masaüstü)", "Transparent (Desktop)"),
    ("white", "Beyaz Tahta", "Whiteboard"),
    ("black", "Siyah Tahta", "Blackboard"),
    ("greenboard", "Yeşil Tahta", "Chalkboard"),
    ("grid_small", "Kareli (Dar)", "Grid (Small)"),
    ("grid_medium", "Kareli (Orta)", "Grid (Medium)"),
    ("grid_large", "Kareli (Geniş)", "Grid (Large)"),
    ("grid_notebook", "Kareli Defter", "Grid Notebook"),
    ("lined_narrow", "Çizgili (Dar)", "Lined (Narrow)"),
    ("lined_wide", "Çizgili (Geniş)", "Lined (Wide)"),
    ("handwriting", "Güzel Yazı", "Handwriting Guide"),
    ("millimeter", "Milimetrik", "Millimeter Paper"),
    ("coordinate", "Koordinat Sistemi", "Coordinate Plane"),
    ("dotted", "Noktalı", "Dot Grid"),
    ("isometric", "İzometrik Noktalı", "Isometric Dots"),
    ("music", "Müzik Dizeği", "Music Staff"),
]

VECTOR_PAPER_IDS: Dict[str, Tuple[str, str]] = {pid: (tr, en) for pid, tr, en in VECTOR_PAPERS}


def paint_vector_paper(painter: QPainter, rect: QRectF, paper_id: str) -> bool:
    """Paint a vector paper inside rect. Returns True if something was painted."""
    if not paper_id or paper_id == "none":
        return False

    x0, y0, w, h = rect.x(), rect.y(), rect.width(), rect.height()
    if w <= 1 or h <= 1:
        return False

    # Scale stroke weights proportionally to a 1080p reference height
    sc = max(0.5, h / 1080.0)

    painter.save()
    painter.setClipRect(rect)

    if paper_id == "white":
        painter.fillRect(rect, QColor("#FFFFFF"))
    elif paper_id == "black":
        painter.fillRect(rect, QColor("#18181B"))
    elif paper_id == "greenboard":
        painter.fillRect(rect, QColor("#1E4635"))
    elif paper_id in ("grid_small", "grid_medium", "grid_large", "grid_notebook"):
        painter.fillRect(rect, QColor("#FCFDFF"))
        step_map = {"grid_small": 28.0, "grid_medium": 44.0, "grid_large": 64.0, "grid_notebook": 40.0}
        step = step_map[paper_id] * sc
        painter.setPen(QPen(QColor("#CBD5E1"), max(0.8, 1.1 * sc)))
        gx = x0
        while gx <= x0 + w:
            painter.drawLine(QPointF(gx, y0), QPointF(gx, y0 + h))
            gx += step
        gy = y0
        while gy <= y0 + h:
            painter.drawLine(QPointF(x0, gy), QPointF(x0 + w, gy))
            gy += step
        if paper_id == "grid_notebook":
            painter.setPen(QPen(QColor("#F87171"), max(1.4, 2.2 * sc)))
            mx = x0 + 170.0 * sc
            painter.drawLine(QPointF(mx, y0), QPointF(mx, y0 + h))
    elif paper_id in ("lined_narrow", "lined_wide"):
        painter.fillRect(rect, QColor("#FCFDFF"))
        step = (44.0 if paper_id == "lined_narrow" else 72.0) * sc
        painter.setPen(QPen(QColor("#94A3B8"), max(0.9, 1.3 * sc)))
        gy = y0 + step
        while gy < y0 + h:
            painter.drawLine(QPointF(x0, gy), QPointF(x0 + w, gy))
            gy += step
        painter.setPen(QPen(QColor("#F87171"), max(1.4, 2.0 * sc)))
        mx = x0 + 165.0 * sc
        painter.drawLine(QPointF(mx, y0), QPointF(mx, y0 + h))
    elif paper_id == "handwriting":
        painter.fillRect(rect, QColor("#FFFFFF"))
        unit = 38.0 * sc
        gap = 56.0 * sc
        pad_x = 56.0 * sc
        gy = y0 + 64.0 * sc
        while gy + 3.0 * unit < y0 + h - 32.0 * sc:
            painter.setPen(QPen(QColor("#60A5FA"), max(1.0, 1.4 * sc), Qt.PenStyle.DashLine))
            painter.drawLine(QPointF(x0 + pad_x, gy), QPointF(x0 + w - pad_x, gy))
            painter.setPen(QPen(QColor("#2563EB"), max(1.2, 1.9 * sc)))
            painter.drawLine(QPointF(x0 + pad_x, gy + unit), QPointF(x0 + w - pad_x, gy + unit))
            painter.drawLine(QPointF(x0 + pad_x, gy + 2.0 * unit), QPointF(x0 + w - pad_x, gy + 2.0 * unit))
            painter.setPen(QPen(QColor("#F87171"), max(1.0, 1.4 * sc), Qt.PenStyle.DashLine))
            painter.drawLine(QPointF(x0 + pad_x, gy + 3.0 * unit), QPointF(x0 + w - pad_x, gy + 3.0 * unit))
            gy += 3.0 * unit + gap
    elif paper_id == "millimeter":
        painter.fillRect(rect, QColor("#FFFDF7"))
        minor = 12.0 * sc
        idx = 0
        gx = x0
        while gx <= x0 + w:
            major = (idx % 5 == 0)
            painter.setPen(QPen(QColor("#F59E0B" if major else "#FDE68A"), (1.6 if major else 0.8) * sc))
            painter.drawLine(QPointF(gx, y0), QPointF(gx, y0 + h))
            gx += minor
            idx += 1
        idx = 0
        gy = y0
        while gy <= y0 + h:
            major = (idx % 5 == 0)
            painter.setPen(QPen(QColor("#F59E0B" if major else "#FDE68A"), (1.6 if major else 0.8) * sc))
            painter.drawLine(QPointF(x0, gy), QPointF(x0 + w, gy))
            gy += minor
            idx += 1
    elif paper_id == "coordinate":
        painter.fillRect(rect, QColor("#FFFFFF"))
        cx, cy = x0 + w / 2.0, y0 + h / 2.0
        step = 48.0 * sc
        painter.setPen(QPen(QColor("#E2E8F0"), max(0.8, 1.1 * sc)))
        gx = cx - math.floor((cx - x0) / step) * step
        while gx <= x0 + w:
            painter.drawLine(QPointF(gx, y0), QPointF(gx, y0 + h))
            gx += step
        gy = cy - math.floor((cy - y0) / step) * step
        while gy <= y0 + h:
            painter.drawLine(QPointF(x0, gy), QPointF(x0 + w, gy))
            gy += step
        slate = QColor("#0F172A")
        painter.setPen(QPen(slate, max(1.6, 2.8 * sc)))
        m = 36.0 * sc
        painter.drawLine(QPointF(x0 + m, cy), QPointF(x0 + w - m, cy))
        painter.drawLine(QPointF(cx, y0 + m), QPointF(cx, y0 + h - m))
        painter.setBrush(QBrush(slate))
        ah = 10.0 * sc
        painter.drawPolygon(QPolygonF([QPointF(x0 + w - m + ah, cy), QPointF(x0 + w - m - ah, cy - ah * 0.8), QPointF(x0 + w - m - ah, cy + ah * 0.8)]))
        painter.drawPolygon(QPolygonF([QPointF(cx, y0 + m - ah), QPointF(cx - ah * 0.8, y0 + m + ah), QPointF(cx + ah * 0.8, y0 + m + ah)]))
        font = QFont("Sans Serif", max(9, int(round(13 * sc))), QFont.Weight.Bold)
        painter.setFont(font)
        painter.drawText(QPointF(x0 + w - m - 16 * sc, cy - 14 * sc), "x")
        painter.drawText(QPointF(cx + 14 * sc, y0 + m + 12 * sc), "y")
    elif paper_id == "dotted":
        painter.fillRect(rect, QColor("#FFFFFF"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor("#94A3B8")))
        step = 44.0 * sc
        rad = max(1.4, 2.2 * sc)
        gx = x0 + step * 0.7
        while gx < x0 + w - step * 0.3:
            gy = y0 + step * 0.7
            while gy < y0 + h - step * 0.3:
                painter.drawEllipse(QPointF(gx, gy), rad, rad)
                gy += step
            gx += step
    elif paper_id == "isometric":
        painter.fillRect(rect, QColor("#FFFFFF"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor("#94A3B8")))
        dx = 48.0 * sc
        dy = dx * math.sqrt(3.0) / 2.0
        rad = max(1.4, 2.2 * sc)
        row = 0
        gy = y0 + 28.0 * sc
        while gy < y0 + h - 18.0 * sc:
            gx = x0 + 28.0 * sc + ((dx / 2.0) if (row % 2 == 1) else 0.0)
            while gx < x0 + w - 18.0 * sc:
                painter.drawEllipse(QPointF(gx, gy), rad, rad)
                gx += dx
            gy += dy
            row += 1
    elif paper_id == "music":
        painter.fillRect(rect, QColor("#FFFFFF"))
        painter.setPen(QPen(QColor("#334155"), max(1.1, 1.8 * sc)))
        sp = 20.0 * sc
        pad_x = 80.0 * sc
        gy = y0 + 100.0 * sc
        while gy + 4.0 * sp < y0 + h - 60.0 * sc:
            for line_i in range(5):
                ly = gy + line_i * sp
                painter.drawLine(QPointF(x0 + pad_x, ly), QPointF(x0 + w - pad_x, ly))
            gy += 190.0 * sc
    else:
        painter.restore()
        return False

    painter.restore()
    return True

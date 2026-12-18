"""100% original procedural classroom background papers and educational vector
graphics generator for TahtaKalem (MIT-licensed, zero copyrighted assets).
"""

from __future__ import annotations

import math
from pathlib import Path

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QImage,
    QPainter,
    QPainterPath,
    QPen,
    QPolygonF,
)
from PyQt6.QtWidgets import QApplication

BG_W, BG_H = 1920, 1080
LIB_S = 600

TEAL = QColor("#0D9488")
SLATE = QColor("#0F172A")
BLUE = QColor("#2563EB")
RED = QColor("#DC2626")
GREEN = QColor("#16A34A")
AMBER = QColor("#D97706")
PURPLE = QColor("#7C3AED")
WHITE = QColor("#FFFFFF")


def _new_bg(fill: QColor) -> QImage:
    img = QImage(BG_W, BG_H, QImage.Format.Format_ARGB32)
    img.fill(fill)
    return img


def _new_lib() -> QImage:
    img = QImage(LIB_S, LIB_S, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.transparent)
    return img


def _p(img: QImage) -> QPainter:
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
    return p


def _save(img: QImage, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(str(path), "PNG")


# ---------------------------------------------------------------------------
# 1. Background Papers (Arka Plan Sayfaları/)
# ---------------------------------------------------------------------------

def generate_backgrounds(base: Path) -> int:
    count = 0

    # Solid boards
    for name, hex_col in [
        ("Beyaz.png", "#FFFFFF"),
        ("Siyah.png", "#18181B"),
        ("Yeşil Tahta.png", "#1E4635"),
    ]:
        _save(_new_bg(QColor(hex_col)), base / name)
        count += 1

    # Kareli (Grid papers)
    for name, step, margin in [
        ("Kareli Dar.png", 28, False),
        ("Kareli Orta.png", 44, False),
        ("Kareli Geniş.png", 64, False),
        ("Kareli Defter.png", 40, True),
    ]:
        img = _new_bg(QColor("#FCFDFF"))
        p = _p(img)
        p.setPen(QPen(QColor("#CBD5E1"), 1.2))
        for x in range(0, BG_W, step):
            p.drawLine(x, 0, x, BG_H)
        for y in range(0, BG_H, step):
            p.drawLine(0, y, BG_W, y)
        if margin:
            p.setPen(QPen(QColor("#F87171"), 2.5))
            p.drawLine(180, 0, 180, BG_H)
        p.end()
        _save(img, base / "Kareli" / name)
        count += 1

    # Çizgili (Lined papers)
    for name, step in [
        ("Çizgili Dar.png", 42),
        ("Çizgili Orta.png", 64),
        ("Çizgili Geniş.png", 88),
    ]:
        img = _new_bg(QColor("#FCFDFF"))
        p = _p(img)
        p.setPen(QPen(QColor("#94A3B8"), 1.5))
        for y in range(step, BG_H, step):
            p.drawLine(0, y, BG_W, y)
        p.setPen(QPen(QColor("#F87171"), 2.2))
        p.drawLine(170, 0, 170, BG_H)
        p.end()
        _save(img, base / "Çizgili" / name)
        count += 1

    # Güzel Yazı (Primary handwriting 4-line guides)
    for name, unit, gap in [("Güzel Yazı 1.png", 36, 56), ("Güzel Yazı 2.png", 48, 72)]:
        img = _new_bg(WHITE)
        p = _p(img)
        y = 70
        while y + 3 * unit < BG_H - 40:
            p.setPen(QPen(QColor("#60A5FA"), 1.5, Qt.PenStyle.DashLine))
            p.drawLine(60, y, BG_W - 60, y)
            p.setPen(QPen(QColor("#2563EB"), 2.0))
            p.drawLine(60, y + unit, BG_W - 60, y + unit)
            p.drawLine(60, y + 2 * unit, BG_W - 60, y + 2 * unit)
            p.setPen(QPen(QColor("#F87171"), 1.5, Qt.PenStyle.DashLine))
            p.drawLine(60, y + 3 * unit, BG_W - 60, y + 3 * unit)
            y += 3 * unit + gap
        p.end()
        _save(img, base / "Güzel Yazı" / name)
        count += 1

    # Milimetrik & Noktalı & Koordinat
    img = _new_bg(QColor("#FFFDF7"))
    p = _p(img)
    for x in range(0, BG_W, 12):
        major = (x % 60 == 0)
        p.setPen(QPen(QColor("#F59E0B" if major else "#FDE68A"), 1.8 if major else 0.9))
        p.drawLine(x, 0, x, BG_H)
    for y in range(0, BG_H, 12):
        major = (y % 60 == 0)
        p.setPen(QPen(QColor("#F59E0B" if major else "#FDE68A"), 1.8 if major else 0.9))
        p.drawLine(0, y, BG_W, y)
    p.end()
    _save(img, base / "Milimetrik" / "Milimetrik.png")
    count += 1

    # Koordinat Sistemi background
    img = _new_bg(WHITE)
    p = _p(img)
    cx, cy = BG_W // 2, BG_H // 2
    step = 48
    p.setPen(QPen(QColor("#E2E8F0"), 1.2))
    for x in range(cx % step, BG_W, step):
        p.drawLine(x, 0, x, BG_H)
    for y in range(cy % step, BG_H, step):
        p.drawLine(0, y, BG_W, y)
    p.setPen(QPen(SLATE, 3.0))
    p.drawLine(40, cy, BG_W - 40, cy)
    p.drawLine(cx, 40, cx, BG_H - 40)
    # Axis arrowheads
    p.setBrush(QBrush(SLATE))
    p.drawPolygon(QPolygonF([QPointF(BG_W - 30, cy), QPointF(BG_W - 50, cy - 9), QPointF(BG_W - 50, cy + 9)]))
    p.drawPolygon(QPolygonF([QPointF(cx, 30), QPointF(cx - 9, 50), QPointF(cx + 9, 50)]))
    p.setFont(QFont("Sans Serif", 14, QFont.Weight.Bold))
    p.drawText(BG_W - 60, cy - 16, "x")
    p.drawText(cx + 14, 54, "y")
    p.end()
    _save(img, base / "Milimetrik" / "Koordinat Sistemi.png")
    count += 1

    # Noktalı & İzometrik Noktalı
    img = _new_bg(WHITE)
    p = _p(img)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(QColor("#94A3B8")))
    for x in range(36, BG_W, 44):
        for y in range(36, BG_H, 44):
            p.drawEllipse(QPointF(x, y), 2.3, 2.3)
    p.end()
    _save(img, base / "Milimetrik" / "Noktalı.png")
    count += 1

    img = _new_bg(WHITE)
    p = _p(img)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(QColor("#94A3B8")))
    dx = 48.0
    dy = dx * math.sqrt(3) / 2.0
    row = 0
    y = 32.0
    while y < BG_H - 20:
        x_off = (dx / 2.0) if (row % 2 == 1) else 0.0
        x = 32.0 + x_off
        while x < BG_W - 20:
            p.drawEllipse(QPointF(x, y), 2.3, 2.3)
            x += dx
        y += dy
        row += 1
    p.end()
    _save(img, base / "Milimetrik" / "İzometrik Noktalı.png")
    count += 1

    # Müzik (5-line staves)
    for name, groups in [("Müzik Dizekli.png", 5), ("Müzik İkili Dizek.png", 3)]:
        img = _new_bg(WHITE)
        p = _p(img)
        p.setPen(QPen(QColor("#334155"), 2.0))
        sp = 20
        if groups == 5:
            y = 110
            for _ in range(5):
                for l in range(5):
                    p.drawLine(90, y + l * sp, BG_W - 90, y + l * sp)
                y += 195
        else:
            y = 110
            for _ in range(3):
                for staff in (0, 110):
                    for l in range(5):
                        p.drawLine(90, y + staff + l * sp, BG_W - 90, y + staff + l * sp)
                p.drawLine(90, y, 90, y + 110 + 4 * sp)
                p.drawLine(BG_W - 90, y, BG_W - 90, y + 110 + 4 * sp)
                y += 320
        p.end()
        _save(img, base / "Müzik" / name)
        count += 1

    # Renkli (Clean pastel & classroom board colors)
    for name, hex_col in [
        ("Açık Mavi.png", "#E0F2FE"),
        ("Krem.png", "#FEF9E7"),
        ("Açık Gri.png", "#F1F5F9"),
        ("Koyu Gri.png", "#334155"),
        ("Açık Yeşil.png", "#DCFCE7"),
        ("Açık Sarı.png", "#FEF9C3"),
        ("Açık Mor.png", "#F3E8FF"),
        ("Açık Pembe.png", "#FCE7F3"),
    ]:
        _save(_new_bg(QColor(hex_col)), base / "Renkli" / name)
        count += 1

    return count


# ---------------------------------------------------------------------------
# 2. Educational Library Graphics (Görseller/)
# ---------------------------------------------------------------------------

def _regular_polygon(cx: float, cy: float, r: float, sides: int, start_deg: float = -90.0) -> QPolygonF:
    pts = []
    for i in range(sides):
        ang = math.radians(start_deg + i * 360.0 / sides)
        pts.append(QPointF(cx + r * math.cos(ang), cy + r * math.sin(ang)))
    return QPolygonF(pts)


def generate_library_graphics(base: Path) -> int:
    count = 0

    def emit(cat: str, name: str, draw_fn) -> None:
        nonlocal count
        img = _new_lib()
        p = _p(img)
        draw_fn(p)
        p.end()
        _save(img, base / cat / name)
        count += 1

    # --- Geometrik Şekiller ---
    stroke_pen = QPen(SLATE, 7.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    fill_teal = QBrush(QColor(13, 148, 136, 40))

    def _poly(poly: QPolygonF):
        def fn(p: QPainter):
            p.setPen(stroke_pen)
            p.setBrush(fill_teal)
            p.drawPolygon(poly)
        return fn

    emit("Geometrik Şekiller", "Eşkenar Üçgen.png", _poly(_regular_polygon(300, 330, 220, 3, -90)))
    emit("Geometrik Şekiller", "Dik Üçgen.png", lambda p: (
        p.setPen(stroke_pen), p.setBrush(fill_teal),
        p.drawPolygon(QPolygonF([QPointF(110, 490), QPointF(110, 110), QPointF(490, 490)])),
        p.setBrush(Qt.BrushStyle.NoBrush),
        p.drawRect(QRectF(110, 435, 55, 55)),
        p.setBrush(QBrush(SLATE)),
        p.drawEllipse(QPointF(137, 463), 6, 6),
    ))
    emit("Geometrik Şekiller", "Kare.png", lambda p: (p.setPen(stroke_pen), p.setBrush(fill_teal), p.drawRect(QRectF(110, 110, 380, 380))))
    emit("Geometrik Şekiller", "Dikdörtgen.png", lambda p: (p.setPen(stroke_pen), p.setBrush(fill_teal), p.drawRect(QRectF(70, 160, 460, 280))))
    emit("Geometrik Şekiller", "Daire.png", lambda p: (p.setPen(stroke_pen), p.setBrush(fill_teal), p.drawEllipse(QPointF(300, 300), 215, 215)))
    emit("Geometrik Şekiller", "Beşgen.png", _poly(_regular_polygon(300, 310, 215, 5, -90)))
    emit("Geometrik Şekiller", "Altıgen.png", _poly(_regular_polygon(300, 300, 215, 6, 0)))
    emit("Geometrik Şekiller", "Sekizgen.png", _poly(_regular_polygon(300, 300, 215, 8, 22.5)))
    emit("Geometrik Şekiller", "Yamuk.png", _poly(QPolygonF([QPointF(165, 165), QPointF(435, 165), QPointF(525, 435), QPointF(75, 435)])))
    emit("Geometrik Şekiller", "Paralelkenar.png", _poly(QPolygonF([QPointF(175, 175), QPointF(525, 175), QPointF(425, 425), QPointF(75, 425)])))
    emit("Geometrik Şekiller", "Eşkenar Dörtgen.png", _poly(QPolygonF([QPointF(300, 80), QPointF(490, 300), QPointF(300, 520), QPointF(110, 300)])))

    def _star(p: QPainter):
        pts = []
        for i in range(10):
            r = 220 if i % 2 == 0 else 92
            ang = math.radians(-90 + i * 36)
            pts.append(QPointF(300 + r * math.cos(ang), 315 + r * math.sin(ang)))
        p.setPen(stroke_pen)
        p.setBrush(QBrush(QColor(245, 158, 11, 70)))
        p.drawPolygon(QPolygonF(pts))
    emit("Geometrik Şekiller", "Yıldız.png", _star)

    # --- Üç Boyutlu Cisimler ---
    dash_pen = QPen(QColor("#64748B"), 4.5, Qt.PenStyle.DashLine)

    def _cube(p: QPainter):
        p.setPen(dash_pen)
        p.drawLine(190, 120, 190, 380)
        p.drawLine(190, 380, 470, 380)
        p.drawLine(190, 380, 110, 460)
        p.setPen(stroke_pen)
        p.setBrush(QBrush(QColor(13, 148, 136, 35)))
        p.drawRect(QRectF(110, 200, 280, 260))
        p.drawPolygon(QPolygonF([QPointF(110, 200), QPointF(190, 120), QPointF(470, 120), QPointF(390, 200)]))
        p.drawPolygon(QPolygonF([QPointF(390, 200), QPointF(470, 120), QPointF(470, 380), QPointF(390, 460)]))
    emit("Üç Boyutlu Cisimler", "Küp.png", _cube)

    def _cylinder(p: QPainter):
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor(13, 148, 136, 35)))
        p.drawRect(QRectF(150, 145, 300, 310))
        p.setPen(dash_pen)
        p.drawArc(QRectF(150, 405, 300, 100), 0, 180 * 16)
        p.setPen(stroke_pen)
        p.drawArc(QRectF(150, 405, 300, 100), 180 * 16, 180 * 16)
        p.drawLine(150, 145, 150, 455)
        p.drawLine(450, 145, 450, 455)
        p.setBrush(QBrush(QColor(13, 148, 136, 55)))
        p.drawEllipse(QRectF(150, 95, 300, 100))
    emit("Üç Boyutlu Cisimler", "Silindir.png", _cylinder)

    def _cone(p: QPainter):
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor(13, 148, 136, 35)))
        p.drawPolygon(QPolygonF([QPointF(300, 95), QPointF(130, 445), QPointF(470, 445)]))
        p.setPen(dash_pen)
        p.drawArc(QRectF(130, 395, 340, 100), 0, 180 * 16)
        p.drawLine(300, 95, 300, 445)
        p.setPen(stroke_pen)
        p.drawArc(QRectF(130, 395, 340, 100), 180 * 16, 180 * 16)
        p.drawLine(300, 95, 130, 445)
        p.drawLine(300, 95, 470, 445)
    emit("Üç Boyutlu Cisimler", "Koni.png", _cone)

    def _sphere(p: QPainter):
        p.setPen(stroke_pen)
        p.setBrush(QBrush(QColor(13, 148, 136, 35)))
        p.drawEllipse(QPointF(300, 300), 210, 210)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(dash_pen)
        p.drawArc(QRectF(90, 235, 420, 130), 0, 180 * 16)
        p.setPen(QPen(SLATE, 5.0))
        p.drawArc(QRectF(90, 235, 420, 130), 180 * 16, 180 * 16)
    emit("Üç Boyutlu Cisimler", "Küre.png", _sphere)

    def _pyramid(p: QPainter):
        p.setPen(dash_pen)
        p.drawLine(300, 95, 220, 385)
        p.drawLine(120, 465, 220, 385)
        p.drawLine(220, 385, 480, 385)
        p.setPen(stroke_pen)
        p.setBrush(QBrush(QColor(13, 148, 136, 35)))
        p.drawPolygon(QPolygonF([QPointF(300, 95), QPointF(120, 465), QPointF(380, 465)]))
        p.drawPolygon(QPolygonF([QPointF(300, 95), QPointF(380, 465), QPointF(480, 385)]))
    emit("Üç Boyutlu Cisimler", "Kare Piramit.png", _pyramid)

    def _tri_prism(p: QPainter):
        p.setPen(dash_pen)
        p.drawLine(210, 150, 210, 370)
        p.drawLine(110, 450, 210, 370)
        p.drawLine(210, 370, 490, 370)
        p.setPen(stroke_pen)
        p.setBrush(QBrush(QColor(13, 148, 136, 35)))
        p.drawPolygon(QPolygonF([QPointF(110, 450), QPointF(210, 150), QPointF(390, 450)]))
        p.drawPolygon(QPolygonF([QPointF(210, 150), QPointF(490, 370), QPointF(390, 450)]))
    emit("Üç Boyutlu Cisimler", "Üçgen Piramit.png", _tri_prism)

    # --- Matematik ve Ölçme ---
    def _coord(p: QPainter):
        p.setPen(QPen(QColor("#CBD5E1"), 2.0))
        for v in range(80, 540, 44):
            p.drawLine(v, 60, v, 540)
            p.drawLine(60, v, 540, v)
        p.setPen(QPen(SLATE, 5.0))
        p.drawLine(50, 300, 550, 300)
        p.drawLine(300, 50, 300, 550)
        p.setBrush(QBrush(SLATE))
        p.drawPolygon(QPolygonF([QPointF(560, 300), QPointF(538, 288), QPointF(538, 312)]))
        p.drawPolygon(QPolygonF([QPointF(300, 40), QPointF(288, 62), QPointF(312, 62)]))
        p.setFont(QFont("Sans Serif", 20, QFont.Weight.Bold))
        p.drawText(530, 282, "x")
        p.drawText(318, 66, "y")
    emit("Matematik ve Ölçme", "Koordinat Düzlemi.png", _coord)

    def _number_line(p: QPainter):
        p.setPen(QPen(SLATE, 6.0))
        p.drawLine(45, 300, 555, 300)
        p.setBrush(QBrush(SLATE))
        p.drawPolygon(QPolygonF([QPointF(570, 300), QPointF(544, 286), QPointF(544, 314)]))
        p.drawPolygon(QPolygonF([QPointF(30, 300), QPointF(56, 286), QPointF(56, 314)]))
        p.setFont(QFont("Sans Serif", 17, QFont.Weight.Bold))
        for i in range(-5, 6):
            x = 300 + i * 44
            p.drawLine(x, 282, x, 318)
            p.drawText(QRectF(x - 22, 326, 44, 30), Qt.AlignmentFlag.AlignCenter, str(i))
    emit("Matematik ve Ölçme", "Sayı Doğrusu.png", _number_line)

    def _unit_circle(p: QPainter):
        p.setPen(QPen(SLATE, 5.0))
        p.setBrush(QBrush(QColor(13, 148, 136, 20)))
        p.drawEllipse(QPointF(300, 300), 200, 200)
        p.drawLine(55, 300, 545, 300)
        p.drawLine(300, 55, 300, 545)
        p.setPen(QPen(TEAL, 4.0))
        ang = math.radians(38)
        px, py = 300 + 200 * math.cos(ang), 300 - 200 * math.sin(ang)
        p.drawLine(QPointF(300, 300), QPointF(px, py))
        p.setPen(QPen(RED, 3.0, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(px, py), QPointF(px, 300))
        p.setFont(QFont("Sans Serif", 16, QFont.Weight.Bold))
        p.setPen(SLATE)
        p.drawText(506, 290, "1")
        p.drawText(308, 92, "1")
        p.drawText(68, 290, "-1")
        p.drawText(308, 522, "-1")
    emit("Matematik ve Ölçme", "Birim Çember.png", _unit_circle)

    def _protractor(p: QPainter):
        cx, cy, r = 300.0, 430.0, 240.0
        p.setPen(QPen(SLATE, 5.0))
        p.setBrush(QBrush(QColor(224, 242, 254, 150)))
        path = QPainterPath(QPointF(cx - r, cy))
        path.arcTo(QRectF(cx - r, cy - r, 2 * r, 2 * r), 180, -180)
        path.closeSubpath()
        p.drawPath(path)
        p.setBrush(QBrush(QColor(255, 255, 255, 190)))
        inner = QPainterPath(QPointF(cx - 120, cy))
        inner.arcTo(QRectF(cx - 120, cy - 120, 240, 240), 180, -180)
        inner.closeSubpath()
        p.drawPath(inner)
        p.setFont(QFont("Sans Serif", 11, QFont.Weight.Bold))
        for deg in range(0, 181, 5):
            rad = math.radians(deg)
            tick = 24 if deg % 30 == 0 else (16 if deg % 10 == 0 else 9)
            p.setPen(QPen(SLATE, 2.6 if deg % 10 == 0 else 1.4))
            p.drawLine(
                QPointF(cx + r * math.cos(rad), cy - r * math.sin(rad)),
                QPointF(cx + (r - tick) * math.cos(rad), cy - (r - tick) * math.sin(rad)),
            )
            if deg % 30 == 0:
                tx = cx + (r - 44) * math.cos(rad)
                ty = cy - (r - 44) * math.sin(rad) - (14 if deg in (0, 180) else 0)
                p.drawText(QRectF(tx - 20, ty - 12, 40, 24), Qt.AlignmentFlag.AlignCenter, f"{deg}°")
        p.setPen(QPen(RED, 3.0))
        p.drawEllipse(QPointF(cx, cy), 6, 6)
    emit("Matematik ve Ölçme", "Açıölçer (İletki).png", _protractor)

    def _ruler(p: QPainter):
        p.setPen(QPen(SLATE, 4.5))
        p.setBrush(QBrush(QColor(254, 243, 199, 210)))
        p.drawRoundedRect(QRectF(30, 220, 540, 140), 10, 10)
        p.setFont(QFont("Sans Serif", 13, QFont.Weight.Bold))
        for mm in range(0, 151):
            x = 50 + mm * (500.0 / 150.0)
            h = 46 if mm % 10 == 0 else (30 if mm % 5 == 0 else 18)
            p.setPen(QPen(SLATE, 2.4 if mm % 10 == 0 else 1.3))
            p.drawLine(QPointF(x, 220), QPointF(x, 220 + h))
            if mm % 10 == 0:
                p.drawText(QRectF(x - 16, 272, 32, 24), Qt.AlignmentFlag.AlignCenter, str(mm // 10))
        p.drawText(QRectF(470, 320, 80, 28), Qt.AlignmentFlag.AlignRight, "cm")
    emit("Matematik ve Ölçme", "Cetvel (15 cm).png", _ruler)

    def _set_square(p: QPainter):
        p.setPen(QPen(SLATE, 5.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(QBrush(QColor(204, 251, 241, 175)))
        outer = QPolygonF([QPointF(100, 510), QPointF(100, 90), QPointF(480, 510)])
        p.drawPolygon(outer)
        p.setBrush(QBrush(QColor(255, 255, 255, 210)))
        inner = QPolygonF([QPointF(165, 450), QPointF(165, 245), QPointF(350, 450)])
        p.drawPolygon(inner)
        p.setFont(QFont("Sans Serif", 15, QFont.Weight.Bold))
        p.drawText(112, 496, "90°")
        p.drawText(112, 165, "30°")
        p.drawText(395, 496, "60°")
    emit("Matematik ve Ölçme", "Gönye 30-60-90.png", _set_square)

    def _venn2(p: QPainter):
        p.setPen(QPen(BLUE, 6.0))
        p.setBrush(QBrush(QColor(37, 99, 235, 38)))
        p.drawEllipse(QPointF(220, 300), 165, 165)
        p.setPen(QPen(TEAL, 6.0))
        p.setBrush(QBrush(QColor(13, 148, 136, 38)))
        p.drawEllipse(QPointF(380, 300), 165, 165)
        p.setFont(QFont("Sans Serif", 22, QFont.Weight.Bold))
        p.setPen(SLATE)
        p.drawText(130, 160, "A")
        p.drawText(455, 160, "B")
    emit("Matematik ve Ölçme", "Venn Şeması (2'li).png", _venn2)

    def _venn3(p: QPainter):
        for (cx, cy, col) in [(300, 215, BLUE), (215, 365, TEAL), (385, 365, AMBER)]:
            p.setPen(QPen(col, 6.0))
            c = QColor(col)
            c.setAlpha(35)
            p.setBrush(QBrush(c))
            p.drawEllipse(QPointF(cx, cy), 145, 145)
    emit("Matematik ve Ölçme", "Venn Şeması (3'lü).png", _venn3)

    def _clock(p: QPainter):
        p.setPen(QPen(SLATE, 8.0))
        p.setBrush(QBrush(WHITE))
        p.drawEllipse(QPointF(300, 300), 220, 220)
        p.setFont(QFont("Sans Serif", 24, QFont.Weight.Bold))
        for h in range(1, 13):
            ang = math.radians(-90 + h * 30)
            p.setPen(QPen(SLATE, 4.0))
            p.drawLine(
                QPointF(300 + 195 * math.cos(ang), 300 + 195 * math.sin(ang)),
                QPointF(300 + 215 * math.cos(ang), 300 + 215 * math.sin(ang)),
            )
            tx = 300 + 162 * math.cos(ang)
            ty = 300 + 162 * math.sin(ang)
            p.drawText(QRectF(tx - 24, ty - 20, 48, 40), Qt.AlignmentFlag.AlignCenter, str(h))
        p.setBrush(QBrush(SLATE))
        p.drawEllipse(QPointF(300, 300), 10, 10)
    emit("Matematik ve Ölçme", "Saat (Boş).png", _clock)

    for fname, slices in [("Kesir Çemberi (4 Parça).png", 4), ("Kesir Çemberi (8 Parça).png", 8)]:
        def _frac(p: QPainter, n=slices):
            p.setPen(QPen(SLATE, 5.0))
            p.setBrush(QBrush(QColor(13, 148, 136, 30)))
            p.drawEllipse(QPointF(300, 300), 210, 210)
            for i in range(n):
                ang = math.radians(i * 360.0 / n)
                p.drawLine(QPointF(300, 300), QPointF(300 + 210 * math.cos(ang), 300 + 210 * math.sin(ang)))
        emit("Matematik ve Ölçme", fname, _frac)

    # --- Fen ve Grafikler ---
    def _bar_chart(p: QPainter):
        p.setPen(QPen(SLATE, 5.0))
        p.drawLine(90, 90, 90, 500)
        p.drawLine(90, 500, 530, 500)
        p.setPen(QPen(QColor("#CBD5E1"), 2.0, Qt.PenStyle.DashLine))
        for y in (160, 245, 330, 415):
            p.drawLine(90, y, 520, y)
        bars = [(130, 220, TEAL), (225, 310, BLUE), (320, 165, AMBER), (415, 270, PURPLE)]
        p.setPen(QPen(SLATE, 3.0))
        for bx, bh, col in bars:
            c = QColor(col)
            c.setAlpha(155)
            p.setBrush(QBrush(c))
            p.drawRect(QRectF(bx, 500 - bh, 65, bh))
    emit("Fen ve Grafikler", "Sütun Grafiği Şablonu.png", _bar_chart)

    for fname, n in [("Tablo (3x3).png", 3), ("Tablo (4x4).png", 4)]:
        def _tbl(p: QPainter, k=n):
            p.setPen(QPen(SLATE, 5.0))
            p.setBrush(QBrush(QColor(255, 255, 255, 230)))
            p.drawRect(QRectF(75, 75, 450, 450))
            p.setBrush(QBrush(QColor(13, 148, 136, 45)))
            step = 450.0 / k
            p.drawRect(QRectF(75, 75, 450, step))
            for i in range(1, k):
                pos = 75 + i * step
                p.drawLine(QPointF(pos, 75), QPointF(pos, 525))
                p.drawLine(QPointF(75, pos), QPointF(525, pos))
        emit("Fen ve Grafikler", fname, _tbl)

    def _compass(p: QPainter):
        p.setPen(QPen(SLATE, 5.0))
        p.setBrush(QBrush(WHITE))
        p.drawEllipse(QPointF(300, 300), 185, 185)
        p.setBrush(QBrush(RED))
        p.drawPolygon(QPolygonF([QPointF(300, 115), QPointF(272, 300), QPointF(328, 300)]))
        p.setBrush(QBrush(SLATE))
        p.drawPolygon(QPolygonF([QPointF(300, 485), QPointF(272, 300), QPointF(328, 300)]))
        p.setFont(QFont("Sans Serif", 28, QFont.Weight.Bold))
        p.setPen(RED)
        p.drawText(QRectF(270, 38, 60, 48), Qt.AlignmentFlag.AlignCenter, "K")
        p.setPen(SLATE)
        p.drawText(QRectF(270, 514, 60, 48), Qt.AlignmentFlag.AlignCenter, "G")
        p.drawText(QRectF(42, 276, 60, 48), Qt.AlignmentFlag.AlignCenter, "B")
        p.drawText(QRectF(498, 276, 60, 48), Qt.AlignmentFlag.AlignCenter, "D")
    emit("Fen ve Grafikler", "Pusula Yönleri.png", _compass)

    def _thermometer(p: QPainter):
        p.setPen(QPen(SLATE, 6.0))
        p.setBrush(QBrush(WHITE))
        p.drawRoundedRect(QRectF(265, 75, 70, 360), 35, 35)
        p.drawEllipse(QPointF(300, 455), 62, 62)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(RED))
        p.drawRect(QRectF(286, 220, 28, 220))
        p.drawEllipse(QPointF(300, 455), 44, 44)
        p.setPen(QPen(SLATE, 3.0))
        for y in range(120, 390, 24):
            p.drawLine(345, y, 375 if (y - 120) % 48 == 0 else 362, y)
    emit("Fen ve Grafikler", "Termometre.png", _thermometer)

    def _optics(p: QPainter):
        p.setPen(QPen(SLATE, 4.0, Qt.PenStyle.DashLine))
        p.drawLine(40, 300, 560, 300)
        p.setPen(QPen(BLUE, 6.0))
        p.setBrush(QBrush(QColor(56, 189, 248, 70)))
        lens = QPainterPath(QPointF(300, 110))
        lens.quadTo(QPointF(355, 300), QPointF(300, 490))
        lens.quadTo(QPointF(245, 300), QPointF(300, 110))
        p.drawPath(lens)
        p.setBrush(QBrush(RED))
        p.setPen(Qt.PenStyle.NoPen)
        for fx, lbl in [(160, "F"), (440, "F'"), (90, "2F"), (510, "2F'")]:
            p.drawEllipse(QPointF(fx, 300), 8, 8)
            p.setPen(SLATE)
            p.setFont(QFont("Sans Serif", 18, QFont.Weight.Bold))
            p.drawText(QRectF(fx - 24, 316, 48, 30), Qt.AlignmentFlag.AlignCenter, lbl)
            p.setPen(Qt.PenStyle.NoPen)
    emit("Fen ve Grafikler", "Optik Eksen ve Mercek.png", _optics)

    # --- İşaretler ve Notlar ---
    def _check(p: QPainter):
        p.setPen(QPen(GREEN, 28.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.drawLine(120, 320, 245, 445)
        p.drawLine(245, 445, 485, 165)
    emit("İşaretler ve Notlar", "Onay İşareti.png", _check)

    def _cross(p: QPainter):
        p.setPen(QPen(RED, 28.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(140, 140, 460, 460)
        p.drawLine(460, 140, 140, 460)
    emit("İşaretler ve Notlar", "Çarpı İşareti.png", _cross)

    def _speech(p: QPainter):
        p.setPen(QPen(TEAL, 8.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(QBrush(WHITE))
        path = QPainterPath()
        path.addRoundedRect(QRectF(70, 100, 460, 290), 42, 42)
        p.drawPath(path)
        p.drawPolygon(QPolygonF([QPointF(170, 386), QPointF(130, 490), QPointF(260, 386)]))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRect(QRectF(174, 376, 82, 18))
    emit("İşaretler ve Notlar", "Konuşma Balonu.png", _speech)

    def _question(p: QPainter):
        p.setPen(QPen(BLUE, 10.0))
        p.setBrush(QBrush(QColor(37, 99, 235, 30)))
        p.drawEllipse(QPointF(300, 300), 215, 215)
        p.setFont(QFont("Sans Serif", 190, QFont.Weight.Bold))
        p.setPen(BLUE)
        p.drawText(QRectF(85, 95, 430, 410), Qt.AlignmentFlag.AlignCenter, "?")
    emit("İşaretler ve Notlar", "Soru İşareti.png", _question)

    def _exclaim(p: QPainter):
        p.setPen(QPen(AMBER, 10.0))
        p.setBrush(QBrush(QColor(245, 158, 11, 35)))
        p.drawEllipse(QPointF(300, 300), 215, 215)
        p.setFont(QFont("Sans Serif", 190, QFont.Weight.Bold))
        p.setPen(AMBER)
        p.drawText(QRectF(85, 95, 430, 410), Qt.AlignmentFlag.AlignCenter, "!")
    emit("İşaretler ve Notlar", "Ünlem İşareti.png", _exclaim)

    def _right_arrow(p: QPainter):
        p.setPen(QPen(TEAL, 8.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(QBrush(QColor(13, 148, 136, 75)))
        p.drawPolygon(QPolygonF([
            QPointF(70, 235), QPointF(330, 235), QPointF(330, 145),
            QPointF(530, 300),
            QPointF(330, 455), QPointF(330, 365), QPointF(70, 365),
        ]))
    emit("İşaretler ve Notlar", "Sağ Ok.png", _right_arrow)

    return count


if __name__ == "__main__":
    app = QApplication([])
    root = Path(__file__).resolve().parent.parent
    bg_cnt = generate_backgrounds(root / "tahta_kalem" / "assets" / "Arka Plan Sayfaları")
    lib_cnt = generate_library_graphics(root / "tahta_kalem" / "assets" / "Görseller")
    print(f"Generated {bg_cnt} original backgrounds and {lib_cnt} original educational library graphics.")

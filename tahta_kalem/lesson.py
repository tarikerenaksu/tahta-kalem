"""Multi-page lesson manager, .tkalem JSON persistence, background autosave,
and native PyQt6 multi-page PDF / PNG export for TahtaKalem.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, List, Optional, Tuple

from PyQt6.QtCore import QBuffer, QIODevice, QMarginsF, QRectF, Qt
from PyQt6.QtGui import QColor, QImage, QPageLayout, QPageSize, QPainter, QPdfWriter, QPixmap

from .constants import PenStyle
from .models import BackgroundItem, CanvasDocument, LibraryItem, Stroke
from .papers import paint_vector_paper
from .settings import get_config_dir


@dataclass
class LessonPage:
    """Single board page holding its CanvasDocument and active vector paper ID."""

    doc: CanvasDocument = field(default_factory=CanvasDocument)
    vector_paper: str = "none"


def _serialize_page(page: LessonPage) -> dict:
    doc = page.doc
    return {
        "vector_paper": page.vector_paper,
        "curtain_visible": doc.curtain_visible,
        "curtain_rect": list(doc.curtain_rect),
        "backgrounds_visible": doc.backgrounds_visible,
        "backgrounds": [{"image_path": b.image_path, "visible": b.visible} for b in doc.backgrounds],
        "library_visible": doc.library_visible,
        "library_items": [
            {
                "image_path": it.image_path,
                "x": it.x,
                "y": it.y,
                "width": it.width,
                "height": it.height,
                "scale_ratio": it.scale_ratio,
                "rotation_angle": it.rotation_angle,
                "visible": it.visible,
            }
            for it in doc.library_items
        ],
        "strokes": [
            {
                "points": [[round(x, 2), round(y, 2)] for x, y in s.points],
                "color": list(s.color),
                "width": s.width,
                "height": s.height,
                "pen_style": int(s.pen_style),
                "is_highlighter": s.is_highlighter,
                "fit_to_curve": s.fit_to_curve,
                "rotation_deg": s.rotation_deg,
                "tip_shape": s.tip_shape,
            }
            for s in doc.strokes
        ],
    }


def _deserialize_page(raw: dict) -> LessonPage:
    doc = CanvasDocument()
    doc.curtain_visible = bool(raw.get("curtain_visible", False))
    cr = raw.get("curtain_rect", [0.0, 0.0, 0.0, 0.0])
    if isinstance(cr, list) and len(cr) == 4:
        doc.curtain_rect = (float(cr[0]), float(cr[1]), float(cr[2]), float(cr[3]))
    doc.backgrounds_visible = bool(raw.get("backgrounds_visible", False))
    for b in raw.get("backgrounds", []):
        doc.backgrounds.append(BackgroundItem(image_path=str(b["image_path"]), visible=bool(b.get("visible", True))))
    doc.library_visible = bool(raw.get("library_visible", False))
    for it in raw.get("library_items", []):
        doc.library_items.append(
            LibraryItem(
                image_path=str(it["image_path"]),
                x=float(it["x"]),
                y=float(it["y"]),
                width=float(it["width"]),
                height=float(it["height"]),
                scale_ratio=float(it.get("scale_ratio", 1.0)),
                rotation_angle=float(it.get("rotation_angle", 0.0)),
                visible=bool(it.get("visible", True)),
            )
        )
    for s in raw.get("strokes", []):
        pts = [(float(p[0]), float(p[1])) for p in s.get("points", []) if len(p) == 2]
        col = tuple(int(c) for c in s.get("color", [255, 0, 0, 157]))
        pstyle = PenStyle(int(s.get("pen_style", 1))) if int(s.get("pen_style", 1)) in (0, 1, 2) else PenStyle.STYLOGRAPH
        doc.strokes.append(
            Stroke(
                points=pts,
                color=col,  # type: ignore[arg-type]
                width=float(s.get("width", 2.0)),
                height=float(s.get("height", 6.0)),
                pen_style=pstyle,
                is_highlighter=bool(s.get("is_highlighter", False)),
                fit_to_curve=bool(s.get("fit_to_curve", True)),
                rotation_deg=float(s.get("rotation_deg", 0.0)),
                tip_shape=str(s.get("tip_shape", "ellipse")),
            )
        )
    return LessonPage(doc=doc, vector_paper=str(raw.get("vector_paper", "none")))


class LessonManager:
    """Multi-page notebook controller with autosave, .tkalem file I/O, and PDF/PNG export."""

    def __init__(self, autosave_dir: Optional[Path] = None) -> None:
        self.pages: List[LessonPage] = [LessonPage()]
        self.current_index: int = 0
        self.autosave_dir: Path = autosave_dir or (get_config_dir() / "autosave")
        self._session_id: str = time.strftime("%Y%m%d-%H%M%S")

    @property
    def current_page(self) -> LessonPage:
        return self.pages[self.current_index]

    @property
    def page_count(self) -> int:
        return len(self.pages)

    def add_page(self, inherit_paper: bool = True) -> LessonPage:
        paper = self.current_page.vector_paper if inherit_paper else "none"
        new_page = LessonPage(doc=CanvasDocument(), vector_paper=paper)
        self.pages.insert(self.current_index + 1, new_page)
        self.current_index += 1
        return new_page

    def prev_page(self) -> bool:
        if self.current_index > 0:
            self.current_index -= 1
            return True
        return False

    def next_page(self) -> bool:
        if self.current_index < len(self.pages) - 1:
            self.current_index += 1
            return True
        return False

    def delete_current_page(self) -> bool:
        if len(self.pages) <= 1:
            self.pages[0].doc.clear_canvas()
            self.pages[0].vector_paper = "none"
            return False
        self.pages.pop(self.current_index)
        self.current_index = min(self.current_index, len(self.pages) - 1)
        return True

    def save_to_file(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "format": "tahta-kalem-lesson",
            "version": 2,
            "current_index": self.current_index,
            "pages": [_serialize_page(p) for p in self.pages],
        }
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    def load_from_file(self, path: Path) -> bool:
        if not path.exists():
            return False
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            raw_pages = raw.get("pages", [])
            if not raw_pages:
                return False
            self.pages = [_deserialize_page(p) for p in raw_pages]
            idx = int(raw.get("current_index", 0))
            self.current_index = max(0, min(len(self.pages) - 1, idx))
            return True
        except Exception:
            return False

    def autosave(self) -> Optional[Path]:
        has_content = any(
            p.doc.strokes or p.doc.backgrounds_visible or p.doc.library_visible or p.doc.curtain_visible or p.vector_paper != "none"
            for p in self.pages
        )
        if not has_content:
            return None
        target = self.autosave_dir / f"ders-{self._session_id}.tkalem"
        try:
            self.save_to_file(target)
            return target
        except OSError:
            return None

    def render_page_to_painter(
        self,
        painter: QPainter,
        page: LessonPage,
        canvas_size: Tuple[int, int],
        target_rect: QRectF,
        paint_stroke_fn: Callable[[QPainter, Stroke], None],
    ) -> None:
        """Render a complete LessonPage into any QPainter (QImage or QPdfWriter)."""
        cw = max(1.0, float(canvas_size[0]))
        ch = max(1.0, float(canvas_size[1]))

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        # Base white paper if transparent desktop
        if not paint_vector_paper(painter, target_rect, page.vector_paper):
            painter.fillRect(target_rect, QColor("#FFFFFF"))

        # Map canvas coordinates onto target_rect cleanly
        sx = target_rect.width() / cw
        sy = target_rect.height() / ch
        painter.translate(target_rect.x(), target_rect.y())
        painter.scale(sx, sy)

        doc = page.doc
        if doc.backgrounds_visible:
            for bg in doc.backgrounds:
                if bg.visible:
                    pm = QPixmap(bg.image_path)
                    if not pm.isNull():
                        painter.drawPixmap(QRectF(0, 0, cw, ch), pm, QRectF(pm.rect()))

        if doc.curtain_visible:
            rx, ry, rw, rh = doc.curtain_rect
            if rw <= 1.0 or rh <= 1.0:
                painter.fillRect(QRectF(0, 0, cw, ch), QColor("#FFFFFF"))
            else:
                # 4 white rectangles surrounding spotlight hole
                painter.fillRect(QRectF(0, 0, cw, ry), QColor("#FFFFFF"))
                painter.fillRect(QRectF(0, ry + rh, cw, max(0.0, ch - ry - rh)), QColor("#FFFFFF"))
                painter.fillRect(QRectF(0, ry, rx, rh), QColor("#FFFFFF"))
                painter.fillRect(QRectF(rx + rw, ry, max(0.0, cw - rx - rw), rh), QColor("#FFFFFF"))

        if doc.library_visible:
            for item in doc.library_items:
                if item.visible:
                    pm = QPixmap(item.image_path)
                    if not pm.isNull():
                        painter.save()
                        icx = item.x + item.width / 2.0
                        icy = item.y + item.height / 2.0
                        painter.translate(icx, icy)
                        painter.rotate(item.rotation_angle)
                        painter.drawPixmap(QRectF(-item.width / 2.0, -item.height / 2.0, item.width, item.height), pm, QRectF(pm.rect()))
                        painter.restore()

        for stroke in doc.strokes:
            paint_stroke_fn(painter, stroke)

        painter.restore()

    def export_page_png_bytes(
        self,
        page_index: int,
        canvas_size: Tuple[int, int],
        paint_stroke_fn: Callable[[QPainter, Stroke], None],
    ) -> bytes:
        w, h = max(320, int(canvas_size[0])), max(180, int(canvas_size[1]))
        img = QImage(w, h, QImage.Format.Format_ARGB32)
        img.fill(QColor("#FFFFFF"))
        p = QPainter(img)
        self.render_page_to_painter(p, self.pages[page_index], (w, h), QRectF(0, 0, w, h), paint_stroke_fn)
        p.end()
        buf = QBuffer()
        buf.open(QIODevice.OpenModeFlag.WriteOnly)
        img.save(buf, "PNG")
        return bytes(buf.data())

    def export_pdf_bytes(
        self,
        canvas_size: Tuple[int, int],
        paint_stroke_fn: Callable[[QPainter, Stroke], None],
    ) -> bytes:
        buf = QBuffer()
        buf.open(QIODevice.OpenModeFlag.WriteOnly)
        writer = QPdfWriter(buf)
        writer.setTitle("TahtaKalem Ders Notları")
        writer.setCreator("TahtaKalem")
        writer.setResolution(150)
        layout = QPageLayout(
            QPageSize(QPageSize.PageSizeId.A4),
            QPageLayout.Orientation.Landscape,
            QMarginsF(8, 8, 8, 8),
            QPageLayout.Unit.Millimeter,
        )
        writer.setPageLayout(layout)

        p = QPainter(writer)
        page_rect = QRectF(0, 0, writer.width(), writer.height())
        for idx, page in enumerate(self.pages):
            if idx > 0:
                writer.newPage()
            self.render_page_to_painter(p, page, canvas_size, page_rect, paint_stroke_fn)
        p.end()
        return bytes(buf.data())

    def export_pdf(
        self,
        output_path: Path,
        canvas_size: Tuple[int, int],
        paint_stroke_fn: Callable[[QPainter, Stroke], None],
    ) -> None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(self.export_pdf_bytes(canvas_size, paint_stroke_fn))

"""Bottom-left and bottom-right quick-summon side arrows (SideArrowLeft / SideArrowRight).

Side-arrow behavior:
- Size: 40 x 43 px at bottom-left and bottom-right corners of screen work area
- Single-click: summons/dismisses the floating toolbar via ToolbarWindow.trigger_side_arrow
- Double-click within 1000 ms: hides the clicked arrow temporarily for 5000 ms, then fades back in
"""

from __future__ import annotations

import time

from PyQt6.QtCore import QRect, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QPainter, QPixmap
from PyQt6.QtWidgets import QWidget

from .constants import SIDE_ARROW_DOUBLE_CLICK_MS, SIDE_ARROW_RESHOW_MS
from .platform_linux import overlay_window_flags
from .settings import get_ui_asset


class SideArrowWindow(QWidget):
    clicked = pyqtSignal(str)  # "left" or "right"

    def __init__(self, side: str, work_area: QRect) -> None:
        super().__init__(None, overlay_window_flags(is_tool=True))
        self.side = side
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setFixedSize(40, 43)

        fname = "sidearrowleft.png" if side == "left" else "sidearrowright.png"
        self._pixmap = QPixmap(str(get_ui_asset(fname)))
        self._last_click_ms: float = 0.0
        self._enabled: bool = True

        self._reshow_timer = QTimer(self)
        self._reshow_timer.setSingleShot(True)
        self._reshow_timer.setInterval(SIDE_ARROW_RESHOW_MS)
        self._reshow_timer.timeout.connect(self._on_reshow)

        self._fade_opacity: float = 1.0
        self._fade_from: float = 0.0
        self._fade_to: float = 1.0
        self._fade_t0: float = 0.0
        self._fade_timer = QTimer(self)
        self._fade_timer.setInterval(16)
        self._fade_timer.timeout.connect(self._tick_fade)

        self.reposition(work_area)

    def reposition(self, work_area: QRect) -> None:
        if self.side == "left":
            x = work_area.left()
        else:
            x = work_area.left() + work_area.width() - self.width()
        y = work_area.top() + work_area.height() - self.height()
        self.move(x, y)

    def set_arrow_enabled(self, enabled: bool) -> None:
        self._enabled = enabled
        self._reshow_timer.stop()
        if enabled:
            self._fade_in()
        else:
            self._fade_out()

    def _fade_in(self) -> None:
        self._fade_from = 0.0
        self._fade_to = 1.0
        self._fade_opacity = 0.0
        self._fade_t0 = time.monotonic() * 1000.0
        self.show()
        self.raise_()
        self._fade_timer.start()
        self.update()

    def _fade_out(self) -> None:
        if not self.isVisible():
            return
        self._fade_from = self._fade_opacity
        self._fade_to = 0.0
        self._fade_t0 = time.monotonic() * 1000.0
        self._fade_timer.start()

    def _tick_fade(self) -> None:
        t = min(1.0, max(0.0, (time.monotonic() * 1000.0 - self._fade_t0) / 500.0))
        self._fade_opacity = self._fade_from + (self._fade_to - self._fade_from) * t
        if t >= 1.0:
            self._fade_timer.stop()
            if self._fade_to <= 0.0:
                self.hide()
        self.update()

    def _on_reshow(self) -> None:
        if self._enabled:
            self._fade_in()

    def paintEvent(self, ev) -> None:  # type: ignore[override]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        painter.setOpacity(self._fade_opacity)
        if not self._pixmap.isNull():
            painter.drawPixmap(0, 0, 40, 43, self._pixmap)
        painter.end()

    def mouseReleaseEvent(self, ev) -> None:  # type: ignore[override]
        if ev.button() != Qt.MouseButton.LeftButton:
            return
        now = time.monotonic() * 1000.0
        if self._last_click_ms > 0 and (now - self._last_click_ms) < SIDE_ARROW_DOUBLE_CLICK_MS:
            # Double-click within 1000 ms -> hide temporarily for 5000 ms
            self._last_click_ms = 0.0
            self.hide()
            self._reshow_timer.start()
            ev.accept()
            return
        self._last_click_ms = now
        self.clicked.emit(self.side)
        ev.accept()

"""Floating main toolbar window, submenus (Pen, ColorSelector, Eraser, Shape, Close),
Favorites bar, and authentic drag/flick/summon physics engine.
"""

from __future__ import annotations

import math
import time
from typing import Callable, List, Optional, Tuple

from PyQt6.QtCore import (
    QPointF,
    QRect,
    QRectF,
    Qt,
    QTimer,
    pyqtSignal,
)
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QPainter,
    QPen,
    QPixmap,
)
from PyQt6.QtWidgets import QWidget

from .constants import (
    COLOR_SELECTOR_COLS,
    COLOR_SELECTOR_GRID,
    COLOR_SELECTOR_ROWS,
    FAV_ICON_FILES,
    FLICK_DAMPING,
    LONG_PRESS_FAV_MS,
    MAX_FAVOURITES,
    PEN_ICON_FILES,
    PEN_SUBMENU_FILES,
    REFERENCE_SCREEN_WIDTH,
    SIZE_RING_GEOMETRY,
    SUMMON_DAMPING,
    SUMMON_VELOCITY_GAIN,
    TOOLBAR_BORDER_WIDTH,
    TOOLBAR_EXPANDED_BASE_HEIGHT,
    TOOLBAR_ICON_SIZE,
    TOOLBAR_MINIMIZED_HEIGHT,
    TOOLBAR_TITLEBAR_HEIGHT,
    DrawState,
    PenStyle,
)
from .platform_linux import overlay_window_flags
from .settings import get_ui_asset

# Drop shadow padding around the floating toolbar border
SHADOW_PAD = 8


def _in_range(val: float, low: float, high: float) -> bool:
    return low < val <= high


def _style_prefix(style: PenStyle) -> str:
    if style == PenStyle.MARKER:
        return "Marker"
    if style == PenStyle.STYLOGRAPH:
        return "Stylograph"
    return "Highlighter"


class SubMenuPopupWindow(QWidget):
    """Tightly-sized frameless translucent submenu popup beside the toolbar.

    Supports: pen, color_selector, eraser, shape, close.
    Handles both left-click actions and right-click / long-press favorite pinning.
    """

    pen_tab_selected = pyqtSignal(int)             # PenStyle
    pen_color_selected = pyqtSignal(int, int)      # (PenStyle, ColorNo 1..6)
    pen_color_selector_requested = pyqtSignal()
    pen_nopen_selected = pyqtSignal(int)           # PenStyle
    pen_size_selected = pyqtSignal(int)            # size 1..6
    cartela_color_selected = pyqtSignal(int, int, int)  # (R, G, B)

    undo_requested = pyqtSignal()
    redo_requested = pyqtSignal()
    curtain_requested = pyqtSignal()
    eraser_selected = pyqtSignal(int)              # 1..4

    shape_selected = pyqtSignal(int)               # DrawState 3..8
    library_requested = pyqtSignal()
    background_requested = pyqtSignal()

    close_confirmed = pyqtSignal()
    add_favourite_requested = pyqtSignal(str)      # fav tag string

    def __init__(self) -> None:
        super().__init__(None, overlay_window_flags(is_tool=True))
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)

        self.kind: Optional[str] = None
        self.is_left: bool = False
        self.active_tab: PenStyle = PenStyle.STYLOGRAPH
        self.ink_size: int = 3
        self.can_undo: bool = False
        self.can_redo: bool = False

        # Long-press timer for touchscreens to pin favorites
        self._lp_timer = QTimer(self)
        self._lp_timer.setSingleShot(True)
        self._lp_timer.setInterval(LONG_PRESS_FAV_MS)
        self._lp_timer.timeout.connect(self._on_long_press)
        self._lp_pos: Optional[Tuple[float, float]] = None
        self._lp_fired: bool = False

        # Time-based fade-in animation (exact smooth 200 ms)
        self._opacity = 1.0
        self._fade_t0 = 0.0
        self._fade_timer = QTimer(self)
        self._fade_timer.setInterval(16)
        self._fade_timer.timeout.connect(self._tick_fade)

        self._pm_cache: dict[str, QPixmap] = {}

    def _pm(self, name: str) -> QPixmap:
        pm = self._pm_cache.get(name)
        if pm is None:
            pm = QPixmap(str(get_ui_asset(name)))
            self._pm_cache[name] = pm
        return pm

    def show_submenu(
        self,
        kind: str,
        anchor_rect: QRect,
        is_left: bool,
        active_tab: PenStyle,
        ink_size: int,
        can_undo: bool,
        can_redo: bool,
    ) -> None:
        self.kind = kind
        self.is_left = is_left
        self.active_tab = active_tab
        self.ink_size = ink_size
        self.can_undo = can_undo
        self.can_redo = can_redo

        sizes = {
            "pen": (169, 147, 24),          # layout: border top=10, GridSubMenuPen top=34 => +24
            "color_selector": (165, 222, 9), # layout: GridColorSelector top=19 => +9
            "eraser": (169, 98, 90),        # layout: GridSubMenuEraser top=100 => +90
            "shape": (169, 129, 114),       # layout: GridSubMenuShape top=124 => +114
            "close": (124, 78, 170),        # layout: GridSubMenuClose top=180 => +170
        }
        w, h, dy = sizes[kind]
        self.setFixedSize(w, h)

        # anchor_rect is the screen geometry of the 46px toolbar border box
        if is_left:
            x = anchor_rect.left() - w
        else:
            x = anchor_rect.right() + 1
        y = anchor_rect.top() + dy
        self.move(x, y)

        self._opacity = 0.0
        self._fade_t0 = time.monotonic() * 1000.0
        self.show()
        self.raise_()
        self._fade_timer.start()
        self.update()

    def hide_submenu(self) -> None:
        self._fade_timer.stop()
        self._lp_timer.stop()
        self.kind = None
        self.hide()

    def _tick_fade(self) -> None:
        elapsed = time.monotonic() * 1000.0 - self._fade_t0
        self._opacity = min(1.0, max(0.0, elapsed / 200.0))
        if self._opacity >= 1.0:
            self._fade_timer.stop()
        self.update()

    def paintEvent(self, ev) -> None:  # type: ignore[override]
        if not self.kind:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        painter.setOpacity(self._opacity)

        if self.kind == "pen":
            right_name, left_name = PEN_SUBMENU_FILES[self.active_tab]
            bg = self._pm(left_name if self.is_left else right_name)
            painter.drawPixmap(0, 0, 169, 147, bg)
            if self.ink_size in SIZE_RING_GEOMETRY:
                sx, sy, sw, sh, sfile = SIZE_RING_GEOMETRY[self.ink_size]
                painter.drawPixmap(sx, sy, sw, sh, self._pm(sfile))
        elif self.kind == "color_selector":
            painter.drawPixmap(0, 0, 165, 222, self._pm("colorselector.png"))
        elif self.kind == "eraser":
            bg = self._pm("submenueraserleft.png" if self.is_left else "submenueraserright.png")
            painter.drawPixmap(0, 0, 169, 98, bg)
            if not self.can_undo:
                painter.drawPixmap(20, 14, 45, 33, self._pm("grayedundo.png"))
            if not self.can_redo:
                painter.drawPixmap(65, 14, 45, 33, self._pm("grayedredo.png"))
        elif self.kind == "shape":
            bg = self._pm("submenushapeleft.png" if self.is_left else "submenushaperight.png")
            painter.drawPixmap(0, 0, 169, 129, bg)
        elif self.kind == "close":
            bg = self._pm("submenucloseleft.png" if self.is_left else "submenucloseright.png")
            painter.drawPixmap(0, 0, 124, 78, bg)
            # Red bold "Kapat" button at (30, 27, 63, 24)
            btn_rect = QRectF(30.0, 27.0, 63.0, 24.0)
            painter.setPen(QPen(QColor(0xFE, 0xDD, 0xD6), 1.0))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(btn_rect)
            font = QFont("Sans Serif", 9, QFont.Weight.Bold)
            painter.setFont(font)
            painter.setPen(QColor(0xE1, 0x16, 0x16))
            painter.drawText(btn_rect, Qt.AlignmentFlag.AlignCenter, "Kapat")

        painter.end()

    def mousePressEvent(self, ev) -> None:  # type: ignore[override]
        pos = (float(ev.position().x()), float(ev.position().y()))
        if ev.button() == Qt.MouseButton.LeftButton:
            self._lp_pos = pos
            self._lp_fired = False
            if self.kind in ("pen", "eraser", "shape"):
                self._lp_timer.start()
        ev.accept()

    def mouseReleaseEvent(self, ev) -> None:  # type: ignore[override]
        self._lp_timer.stop()
        pos = (float(ev.position().x()), float(ev.position().y()))
        if ev.button() == Qt.MouseButton.RightButton:
            self.handle_right_click(pos[0], pos[1])
            ev.accept()
            return
        if ev.button() == Qt.MouseButton.LeftButton:
            if self._lp_fired:
                self._lp_fired = False
                ev.accept()
                return
            self.handle_left_click(pos[0], pos[1])
            ev.accept()

    def _on_long_press(self) -> None:
        if self._lp_pos is not None:
            self._lp_fired = True
            self.handle_right_click(self._lp_pos[0], self._lp_pos[1])

    def handle_left_click(self, x: float, y: float) -> None:
        if self.kind == "pen":
            # Tabs: 10 < y <= 32
            if _in_range(y, 10, 32):
                if _in_range(x, 16, 65):
                    self.active_tab = PenStyle.MARKER
                    self.pen_tab_selected.emit(int(PenStyle.MARKER))
                    self.update()
                elif _in_range(x, 65, 106):
                    self.active_tab = PenStyle.STYLOGRAPH
                    self.pen_tab_selected.emit(int(PenStyle.STYLOGRAPH))
                    self.update()
                elif _in_range(x, 106, 152):
                    self.active_tab = PenStyle.HIGHLIGHTER
                    self.pen_tab_selected.emit(int(PenStyle.HIGHLIGHTER))
                    self.update()
            # Colors Row 1: 32 < y <= 69
            elif _in_range(y, 32, 69):
                if _in_range(x, 16, 50):
                    self.pen_color_selected.emit(int(self.active_tab), 1)
                elif _in_range(x, 50, 84):
                    self.pen_color_selected.emit(int(self.active_tab), 2)
                elif _in_range(x, 84, 118):
                    self.pen_color_selected.emit(int(self.active_tab), 3)
                elif _in_range(x, 118, 152):
                    self.pen_color_selected.emit(int(self.active_tab), 4)
            # Colors Row 2: 69 < y <= 105
            elif _in_range(y, 69, 105):
                if _in_range(x, 16, 50):
                    self.pen_color_selected.emit(int(self.active_tab), 5)
                elif _in_range(x, 50, 84):
                    self.pen_color_selected.emit(int(self.active_tab), 6)
                elif _in_range(x, 84, 118):
                    self.pen_color_selector_requested.emit()
                elif _in_range(x, 118, 152):
                    self.pen_nopen_selected.emit(int(self.active_tab))
            # Sizes Row: 105 < y <= 137
            elif _in_range(y, 105, 137):
                size_bounds = [(16, 31, 1), (31, 50, 2), (50, 70, 3), (70, 94, 4), (94, 121, 5), (121, 151, 6)]
                for lo, hi, sz in size_bounds:
                    if _in_range(x, lo, hi):
                        self.ink_size = sz
                        self.pen_size_selected.emit(sz)
                        self.update()
                        break

        elif self.kind == "color_selector":
            for r_idx, (ylo, yhi) in enumerate(COLOR_SELECTOR_ROWS):
                if _in_range(y, ylo, yhi):
                    for c_idx, (xlo, xhi) in enumerate(COLOR_SELECTOR_COLS):
                        if _in_range(x, xlo, xhi):
                            r, g, b = COLOR_SELECTOR_GRID[r_idx][c_idx]
                            self.cartela_color_selected.emit(r, g, b)
                            return

        elif self.kind == "eraser":
            if _in_range(y, 12, 48):
                if _in_range(x, 16, 65):
                    self.undo_requested.emit()
                elif _in_range(x, 65, 110):
                    self.redo_requested.emit()
                elif _in_range(x, 110, 153):
                    self.curtain_requested.emit()
            elif _in_range(y, 48, 86):
                if _in_range(x, 16, 47):
                    self.eraser_selected.emit(1)
                elif _in_range(x, 47, 76):
                    self.eraser_selected.emit(2)
                elif _in_range(x, 76, 111):
                    self.eraser_selected.emit(3)
                elif _in_range(x, 111, 153):
                    self.eraser_selected.emit(4)

        elif self.kind == "shape":
            if _in_range(y, 12, 43):
                if _in_range(x, 16, 65):
                    self.shape_selected.emit(int(DrawState.LINE))
                elif _in_range(x, 65, 106):
                    self.shape_selected.emit(int(DrawState.DASH_LINE))
                elif _in_range(x, 106, 153):
                    self.shape_selected.emit(int(DrawState.ARROW))
            elif _in_range(y, 43, 79):
                if _in_range(x, 16, 65):
                    self.shape_selected.emit(int(DrawState.RECTANGLE))
                elif _in_range(x, 65, 106):
                    self.shape_selected.emit(int(DrawState.ELLIPSE))
                elif _in_range(x, 106, 153):
                    self.shape_selected.emit(int(DrawState.TRIANGLE))
            elif _in_range(y, 79, 117):
                if _in_range(x, 16, 84):
                    self.library_requested.emit()
                elif _in_range(x, 84, 153):
                    self.background_requested.emit()

        elif self.kind == "close":
            if 30 <= x <= 93 and 27 <= y <= 51:
                self.close_confirmed.emit()

    def handle_right_click(self, x: float, y: float) -> None:
        tag: Optional[str] = None
        if self.kind == "pen":
            pref = _style_prefix(self.active_tab)
            if _in_range(y, 32, 69):
                if _in_range(x, 16, 50):
                    tag = f"{pref}Red"
                elif _in_range(x, 50, 84):
                    tag = f"{pref}Blue"
                elif _in_range(x, 84, 118):
                    tag = f"{pref}Green"
                elif _in_range(x, 118, 152):
                    tag = "HighlighterYellow" if self.active_tab == PenStyle.HIGHLIGHTER else f"{pref}Orange"
            elif _in_range(y, 69, 105):
                if _in_range(x, 16, 50):
                    tag = f"{pref}Black"
                elif _in_range(x, 50, 84):
                    tag = f"{pref}White"
                elif _in_range(x, 84, 118):
                    tag = f"{pref}ColorFul"
                elif _in_range(x, 118, 152):
                    tag = f"{pref}NoPen"
            elif _in_range(y, 105, 137):
                size_bounds = [(16, 31, "Size1"), (31, 50, "Size2"), (50, 70, "Size3"), (70, 94, "Size4"), (94, 121, "Size5"), (121, 151, "Size6")]
                for lo, hi, sname in size_bounds:
                    if _in_range(x, lo, hi):
                        tag = sname
                        break
        elif self.kind == "eraser":
            if _in_range(y, 12, 48):
                if _in_range(x, 16, 65):
                    tag = "Undo"
                elif _in_range(x, 65, 110):
                    tag = "Redo"
                elif _in_range(x, 110, 153):
                    tag = "Curtain"
            elif _in_range(y, 48, 86):
                if _in_range(x, 16, 47):
                    tag = "Eraser1"
                elif _in_range(x, 47, 76):
                    tag = "Eraser2"
                elif _in_range(x, 76, 111):
                    tag = "Eraser3"
                elif _in_range(x, 111, 153):
                    tag = "Eraser4"
        elif self.kind == "shape":
            if _in_range(y, 12, 43):
                if _in_range(x, 16, 65):
                    tag = "Line"
                elif _in_range(x, 65, 106):
                    tag = "DashLine"
                elif _in_range(x, 106, 153):
                    tag = "Arrow"
            elif _in_range(y, 43, 79):
                if _in_range(x, 16, 65):
                    tag = "Rectangle"
                elif _in_range(x, 65, 106):
                    tag = "Ellipse"
                elif _in_range(x, 106, 153):
                    tag = "Triangle"
            elif _in_range(y, 79, 117):
                if _in_range(x, 16, 84):
                    tag = "Library"
                elif _in_range(x, 84, 153):
                    tag = "Background"

        if tag:
            self.add_favourite_requested.emit(tag)


class ToolbarWindow(QWidget):
    """Floating vertical main menu bar with authentic physics & favorites bar."""

    hand_pen_clicked = pyqtSignal()
    pen_clicked = pyqtSignal()
    eraser_clicked = pyqtSignal()
    shape_clicked = pyqtSignal()
    settings_clicked = pyqtSignal()
    close_clicked = pyqtSignal()
    fav_clicked = pyqtSignal(str)
    fav_removed = pyqtSignal(int)
    drag_started = pyqtSignal()

    def __init__(self, work_area: QRect) -> None:
        super().__init__(None, overlay_window_flags(is_tool=True))
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)

        self.work_area = work_area
        self.is_minimized: bool = True
        self.draw_state: DrawState = DrawState.PEN
        self.pen_style: PenStyle = PenStyle.STYLOGRAPH
        self.color_no: int = 2
        self.is_nopen: bool = False
        self.can_undo: bool = False
        self.can_redo: bool = False
        self.favourites: List[str] = []

        # Drag & flick physics (exact motion damping: 0.998^dt for flick, 0.9976^dt for glide)
        self._dragging: bool = False
        self._drag_offset: QPointF = QPointF()
        self._vel_sample_pos: Tuple[float, float] = (0.0, 0.0)
        self._vel_sample_t: float = 0.0
        self._vx: float = 0.0
        self._vy: float = 0.0
        self._phys_damping: float = FLICK_DAMPING
        self._phys_last_t: float = 0.0
        self._phys_x: float = 0.0
        self._phys_y: float = 0.0

        self._vel_timer = QTimer(self)
        self._vel_timer.setInterval(100)
        self._vel_timer.timeout.connect(self._sample_velocity)

        self._phys_timer = QTimer(self)
        self._phys_timer.setInterval(8)  # ~120 Hz smooth animation using exact dt in ms
        self._phys_timer.timeout.connect(self._tick_physics)

        # Long-press timer for removing favorites on touchscreen
        self._fav_lp_timer = QTimer(self)
        self._fav_lp_timer.setSingleShot(True)
        self._fav_lp_timer.setInterval(LONG_PRESS_FAV_MS)
        self._fav_lp_timer.timeout.connect(self._on_fav_long_press)
        self._fav_lp_idx: int = -1
        self._fav_lp_fired: bool = False

        self._pm_cache: dict[str, QPixmap] = {}

        # Per-element fade animations matching smooth (tick 300ms, fav 500ms, pen 1500ms, close 200ms)
        self._tick_opacity: float = 1.0
        self._tick_t0: float = 0.0
        self._pen_opacity: float = 1.0
        self._pen_t0: float = 0.0
        self._fav_anim_from: int = 999
        self._fav_opacity: float = 1.0
        self._fav_t0: float = 0.0
        self._win_opacity: float = 1.0
        self._close_t0: float = 0.0
        self._close_cb: Optional[Callable[[], None]] = None
        self._ui_anim_timer = QTimer(self)
        self._ui_anim_timer.setInterval(16)
        self._ui_anim_timer.timeout.connect(self._tick_ui_anims)

        self._update_geometry_size()

    def animate_tick(self) -> None:
        """Smooth ChangeTickOfMode(): 300 ms fade-in."""
        self._tick_opacity = 0.0
        self._tick_t0 = time.monotonic() * 1000.0
        if not self._ui_anim_timer.isActive():
            self._ui_anim_timer.start()
        self.update()

    def animate_pen_fade_in(self) -> None:
        """Smooth NoPen -> Active fade-in: 1500 ms."""
        self._pen_opacity = 0.0
        self._pen_t0 = time.monotonic() * 1000.0
        if not self._ui_anim_timer.isActive():
            self._ui_anim_timer.start()
        self.update()

    def animate_fav_from(self, start_index: int) -> None:
        """Smooth SetFavIcon / Fav_MouseRightButtonUp: 500 ms fade-in."""
        self._fav_anim_from = start_index
        self._fav_opacity = 0.0
        self._fav_t0 = time.monotonic() * 1000.0
        if not self._ui_anim_timer.isActive():
            self._ui_anim_timer.start()
        self.update()

    def animate_close_fade_out(self, on_done: Callable[[], None]) -> None:
        """Smooth 200 ms fade-out before exit."""
        self._close_cb = on_done
        self._close_t0 = time.monotonic() * 1000.0
        if not self._ui_anim_timer.isActive():
            self._ui_anim_timer.start()

    def _tick_ui_anims(self) -> None:
        now = time.monotonic() * 1000.0
        active = False
        if self._tick_opacity < 1.0:
            self._tick_opacity = min(1.0, (now - self._tick_t0) / 300.0)
            if self._tick_opacity < 1.0:
                active = True
        if self._pen_opacity < 1.0:
            self._pen_opacity = min(1.0, (now - self._pen_t0) / 1500.0)
            if self._pen_opacity < 1.0:
                active = True
        if self._fav_opacity < 1.0:
            self._fav_opacity = min(1.0, (now - self._fav_t0) / 500.0)
            if self._fav_opacity < 1.0:
                active = True
            else:
                self._fav_anim_from = 999
        if self._close_cb is not None:
            self._win_opacity = max(0.0, 1.0 - (now - self._close_t0) / 200.0)
            if self._win_opacity > 0.0:
                active = True
            else:
                cb = self._close_cb
                self._close_cb = None
                self._ui_anim_timer.stop()
                cb()
                return
        if not active:
            self._ui_anim_timer.stop()
        self.update()

    def _pm(self, name: str) -> QPixmap:
        pm = self._pm_cache.get(name)
        if pm is None:
            pm = QPixmap(str(get_ui_asset(name)))
            self._pm_cache[name] = pm
        return pm

    @property
    def border_height(self) -> int:
        if self.is_minimized:
            return TOOLBAR_MINIMIZED_HEIGHT
        return TOOLBAR_EXPANDED_BASE_HEIGHT + len(self.favourites) * TOOLBAR_ICON_SIZE

    @property
    def border_screen_rect(self) -> QRect:
        """Screen coordinates of the 46px orange-bordered bar (excluding shadow padding)."""
        return QRect(
            self.x() + SHADOW_PAD,
            self.y() + SHADOW_PAD,
            TOOLBAR_BORDER_WIDTH,
            self.border_height,
        )

    def move_border_to(self, screen_x: int, screen_y: int) -> None:
        self.move(screen_x - SHADOW_PAD, screen_y - SHADOW_PAD)

    def _update_geometry_size(self) -> None:
        w = TOOLBAR_BORDER_WIDTH + SHADOW_PAD * 2
        h = self.border_height + SHADOW_PAD * 2
        self.setFixedSize(w, h)
        # Keep inside work_area vertically when expanding
        br = self.border_screen_rect
        max_top = self.work_area.bottom() - self.border_height - 10
        if not self.is_minimized and br.top() > max_top:
            self.move_border_to(br.left(), max(self.work_area.top(), max_top))
        self.update()

    def set_minimized(self, minimized: bool) -> None:
        self.is_minimized = minimized
        self._update_geometry_size()

    def set_work_area(self, rect: QRect) -> None:
        self.work_area = rect

    def sync_state(
        self,
        draw_state: DrawState,
        pen_style: PenStyle,
        color_no: int,
        is_nopen: bool,
        can_undo: bool,
        can_redo: bool,
        favourites: List[str],
    ) -> None:
        self.draw_state = draw_state
        self.pen_style = pen_style
        self.color_no = color_no
        self.is_nopen = is_nopen
        self.can_undo = can_undo
        self.can_redo = can_redo
        self.favourites = list(favourites)
        self._update_geometry_size()

    def should_open_submenu_left(self) -> bool:
        # Exact motion formula: cnvMainMenu.Margin.Left + 470 > Width
        # Since border.left = cnvMainMenu.Left + 177, that equals border.left + 293 > work_area.right
        return (self.border_screen_rect.left() - self.work_area.left()) + 293 > self.work_area.width()

    def max_favourites_for_screen(self) -> int:
        return min(MAX_FAVOURITES, max(1, round(self.work_area.width() * 12.0 / 1366.0)))

    # --- Physics & Glide Animations ---

    def stop_physics(self) -> None:
        self._phys_timer.stop()
        self._vel_timer.stop()
        self._vx = 0.0
        self._vy = 0.0

    def glide_to_point(self, target_x: float, target_y: float) -> None:
        """Short-gesture summon glide (exact motion: v = 4.9 * delta / 1920, damping 0.9976^dt)."""
        self.stop_physics()
        br = self.border_screen_rect
        cur_x = float(br.left())
        cur_y = float(br.top())
        # Target center offset from motion: targetX = pStart.X + border.W/2, targetY = pStart.Y - border.H/2
        tx = target_x + TOOLBAR_BORDER_WIDTH / 2.0
        ty = target_y - self.border_height / 2.0
        self._vx = SUMMON_VELOCITY_GAIN * (tx - cur_x) / REFERENCE_SCREEN_WIDTH
        self._vy = SUMMON_VELOCITY_GAIN * (ty - cur_y) / REFERENCE_SCREEN_WIDTH
        self._start_physics(SUMMON_DAMPING)

    def trigger_side_arrow(self, side: str) -> None:
        """Single-click left/right side arrow summon or dismiss (exact motion formula)."""
        self.stop_physics()
        br = self.border_screen_rect
        wa = self.work_area
        cur_left = float(br.left() - wa.left())
        if side == "left":
            if abs(0.0 - cur_left) < 100.0:
                self._vx = SUMMON_VELOCITY_GAIN * (-float(wa.width()) - cur_left) / REFERENCE_SCREEN_WIDTH
            else:
                self._vx = SUMMON_VELOCITY_GAIN * (0.0 - cur_left) / REFERENCE_SCREEN_WIDTH
        else:
            cur_right = cur_left + TOOLBAR_BORDER_WIDTH
            if wa.width() - cur_right < 100.0:
                self._vx = SUMMON_VELOCITY_GAIN * (2.0 * float(wa.width()) - cur_right) / REFERENCE_SCREEN_WIDTH
            else:
                self._vx = SUMMON_VELOCITY_GAIN * (float(wa.width()) - cur_right) / REFERENCE_SCREEN_WIDTH
        self._vy = 0.0
        self._start_physics(SUMMON_DAMPING)

    def _start_physics(self, damping: float) -> None:
        br = self.border_screen_rect
        self._phys_x = float(br.left())
        self._phys_y = float(br.top())
        self._phys_damping = damping
        self._phys_last_t = time.monotonic() * 1000.0
        self._phys_timer.start()

    def _sample_velocity(self) -> None:
        now = time.monotonic() * 1000.0
        dt = max(1.0, now - self._vel_sample_t)
        br = self.border_screen_rect
        self._vx = (br.left() - self._vel_sample_pos[0]) / dt
        self._vy = (br.top() - self._vel_sample_pos[1]) / dt
        self._vel_sample_pos = (float(br.left()), float(br.top()))
        self._vel_sample_t = now

    def _tick_physics(self) -> None:
        now = time.monotonic() * 1000.0
        dt = max(1.0, min(50.0, now - self._phys_last_t))
        self._phys_last_t = now

        factor = self._phys_damping ** dt
        self._vx *= factor
        self._vy *= factor

        dx = self._vx * dt
        dy = self._vy * dt

        nx = self._phys_x + dx
        ny = self._phys_y + dy

        min_x = float(self.work_area.left())
        max_x = float(self.work_area.left() + self.work_area.width() - TOOLBAR_BORDER_WIDTH)
        min_y = float(self.work_area.top())
        max_y = float(self.work_area.top() + self.work_area.height() - self.border_height)

        if nx > max_x:
            nx = max_x
            self._vx = -self._vx * 0.75
        elif nx < min_x:
            nx = min_x
            self._vx = -self._vx * 0.75

        if ny > max_y:
            ny = max_y
            self._vy = -self._vy * 0.75
        elif ny < min_y:
            ny = min_y
            self._vy = -self._vy * 0.75

        self._phys_x = nx
        self._phys_y = ny
        self.move_border_to(int(round(nx)), int(round(ny)))

        if abs(self._vx) < 0.03 and abs(self._vy) < 0.03:
            self._phys_timer.stop()
            self._vx = 0.0
            self._vy = 0.0

    # --- Painting ---

    def paintEvent(self, ev) -> None:  # type: ignore[override]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        painter.setOpacity(self._win_opacity)

        bx = SHADOW_PAD
        by = SHADOW_PAD
        bw = TOOLBAR_BORDER_WIDTH
        bh = self.border_height

        # Soft drop shadow
        for pad, alpha in ((6, 14), (4, 24), (2, 42)):
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(0, 0, 0, alpha))
            painter.drawRoundedRect(QRectF(bx - pad / 2.0, by - pad / 2.0, bw + pad, bh + pad), 3.0, 3.0)

        # White interior + #0D9488 2px border (exact borderMainMenu)
        painter.setBrush(QBrush(QColor(255, 255, 255, 255)))
        painter.setPen(QPen(QColor(0x0D, 0x94, 0x88), 2.0))
        painter.drawRoundedRect(QRectF(bx + 1, by + 1, bw - 2, bh - 2), 1.0, 1.0)

        ix = bx + 2  # 42px cell centered inside 46px border

        def draw_cell_icon(x: int, y: int, pm: QPixmap, pad: int = 1) -> None:
            if pm.isNull():
                return
            box = 42 - pad * 2
            scaled = pm.scaled(box, box, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            ox = x + (42 - scaled.width()) // 2
            oy = y + (42 - scaled.height()) // 2
            painter.drawPixmap(ox, oy, scaled)

        def draw_tick(y: int) -> None:
            tick_pm = self._pm("tick.png")
            if tick_pm.isNull():
                return
            painter.save()
            painter.setOpacity(self._win_opacity * self._tick_opacity)
            # tick.png natural size is 20x16 -> draw at natural 16x13 aspect ratio cleanly inside cell
            painter.drawPixmap(ix + 25, y + 27, 16, 13, tick_pm)
            painter.restore()

        # 1. Title bar (42 x 30) at y = by + 2
        painter.drawPixmap(ix, by + 2, 42, 30, self._pm("titlebar.png"))

        # 2. Hand / Pen minimize-expand button (42 x 42) at y = by + 32
        hp_img = "pen.png" if self.is_minimized else "hand.png"
        draw_cell_icon(ix, by + 32, self._pm(hp_img), pad=2)

        if not self.is_minimized:
            # 3. Pen button (42 x 42) at y = by + 74
            c_key = 0 if self.is_nopen else self.color_no
            pen_file = PEN_ICON_FILES.get(self.pen_style, {}).get(c_key, "stylographblue.png")
            painter.save()
            painter.setOpacity(self._win_opacity * self._pen_opacity)
            draw_cell_icon(ix, by + 74, self._pm(pen_file), pad=2)
            painter.restore()
            if self.draw_state == DrawState.PEN and not self.is_nopen:
                draw_tick(by + 74)

            # 4. Eraser button (42 x 42) at y = by + 116
            draw_cell_icon(ix, by + 116, self._pm("eraser.png"), pad=2)
            if self.draw_state == DrawState.ERASER:
                draw_tick(by + 116)

            # 5. Shape button (42 x 42) at y = by + 158
            draw_cell_icon(ix, by + 158, self._pm("shapes.png"), pad=2)
            if self.draw_state in (
                DrawState.LINE,
                DrawState.DASH_LINE,
                DrawState.ARROW,
                DrawState.RECTANGLE,
                DrawState.ELLIPSE,
                DrawState.TRIANGLE,
            ):
                draw_tick(by + 158)

            # 6. Favourite icons (42 x 42 each) starting at y = by + 200
            for idx, tag in enumerate(self.favourites):
                fy = by + 200 + idx * 42
                fname = self._fav_icon_for_tag(tag)
                if idx >= self._fav_anim_from and self._fav_opacity < 1.0:
                    painter.save()
                    painter.setOpacity(self._win_opacity * self._fav_opacity)
                    draw_cell_icon(ix, fy, self._pm(fname), pad=2)
                    painter.restore()
                else:
                    draw_cell_icon(ix, fy, self._pm(fname), pad=2)

            # 7. Settings (21x21) & Close (21x21) at bottom
            bottom_y = by + 200 + len(self.favourites) * 42
            painter.drawPixmap(ix + 1, bottom_y + 1, 19, 19, self._pm("settings.png"))
            painter.drawPixmap(ix + 22, bottom_y + 1, 19, 19, self._pm("close.png"))

        painter.end()

    def _fav_icon_for_tag(self, tag: str) -> str:
        if tag == "Undo":
            return "favundo.png" if self.can_undo else "favgrayedundo.png"
        if tag == "Redo":
            return "favredo.png" if self.can_redo else "favgrayedredo.png"
        return FAV_ICON_FILES.get(tag, "favline.png")

    # --- Mouse Events ---

    def _hit_fav_index(self, lx: float, ly: float) -> int:
        if self.is_minimized or not self.favourites:
            return -1
        if 2 <= lx <= 44:
            rel = ly - 200.0
            if rel >= 0:
                idx = int(rel // 42)
                if 0 <= idx < len(self.favourites):
                    return idx
        return -1

    def mousePressEvent(self, ev) -> None:  # type: ignore[override]
        lx = float(ev.position().x()) - SHADOW_PAD
        ly = float(ev.position().y()) - SHADOW_PAD

        if ev.button() == Qt.MouseButton.LeftButton:
            # TitleBar drag area: y in [2..32]
            if 2 <= lx <= 44 and 2 <= ly <= 32:
                self.stop_physics()
                self._dragging = True
                self._drag_offset = ev.globalPosition() - QPointF(self.x(), self.y())
                br = self.border_screen_rect
                self._vel_sample_pos = (float(br.left()), float(br.top()))
                self._vel_sample_t = time.monotonic() * 1000.0
                self._vel_timer.start()
                self.drag_started.emit()
                ev.accept()
                return

            fav_idx = self._hit_fav_index(lx, ly)
            if fav_idx >= 0:
                self._fav_lp_idx = fav_idx
                self._fav_lp_fired = False
                self._fav_lp_timer.start()
        ev.accept()

    def mouseMoveEvent(self, ev) -> None:  # type: ignore[override]
        if self._dragging and (ev.buttons() & Qt.MouseButton.LeftButton):
            new_pos = ev.globalPosition() - self._drag_offset
            self.move(int(round(new_pos.x())), int(round(new_pos.y())))
            ev.accept()
            return
        super().mouseMoveEvent(ev)

    def mouseReleaseEvent(self, ev) -> None:  # type: ignore[override]
        self._fav_lp_timer.stop()
        lx = float(ev.position().x()) - SHADOW_PAD
        ly = float(ev.position().y()) - SHADOW_PAD

        if self._dragging and ev.button() == Qt.MouseButton.LeftButton:
            self._dragging = False
            if abs(self._vx) < 0.1 or abs(self._vy) < 0.1:
                self._sample_velocity()
            self._vel_timer.stop()
            if abs(self._vx) > 0.05 or abs(self._vy) > 0.05:
                self._start_physics(FLICK_DAMPING)
            ev.accept()
            return

        if ev.button() == Qt.MouseButton.RightButton:
            fav_idx = self._hit_fav_index(lx, ly)
            if fav_idx >= 0:
                self.fav_removed.emit(fav_idx)
            ev.accept()
            return

        if ev.button() != Qt.MouseButton.LeftButton:
            return

        if self._fav_lp_fired:
            self._fav_lp_fired = False
            ev.accept()
            return

        # Button hit-tests inside 46px border
        if not (2 <= lx <= 44):
            return

        if 32 <= ly < 74:
            self.hand_pen_clicked.emit()
            return
        if self.is_minimized:
            return
        if 74 <= ly < 116:
            self.pen_clicked.emit()
        elif 116 <= ly < 158:
            self.eraser_clicked.emit()
        elif 158 <= ly < 200:
            self.shape_clicked.emit()
        else:
            fav_idx = self._hit_fav_index(lx, ly)
            if fav_idx >= 0:
                self.fav_clicked.emit(self.favourites[fav_idx])
                return
            bottom_y = 200 + len(self.favourites) * 42
            if bottom_y <= ly <= bottom_y + 21:
                if lx < 23:
                    self.settings_clicked.emit()
                else:
                    self.close_clicked.emit()

    def _on_fav_long_press(self) -> None:
        if 0 <= self._fav_lp_idx < len(self.favourites):
            self._fav_lp_fired = True
            self.fav_removed.emit(self._fav_lp_idx)
            self._fav_lp_idx = -1

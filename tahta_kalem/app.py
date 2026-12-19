"""Main application coordinator (TahtaKalemApp) tying together:
- CanvasOverlayWindow (fullscreen transparent drawing/curtain/library/gesture layer)
- ToolbarWindow (floating main menu, favorites bar, flick & glide physics)
- SubMenuPopupWindow (Pen, ColorSelector, Eraser, Shape, Close submenus)
- SideArrowWindow (left & right bottom-corner summon arrows)
- SettingsWindow (8-section configuration dialog + XDG autostart)
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional

from PyQt6.QtCore import QObject, QRect, Qt, QTimer
from PyQt6.QtGui import QIcon, QPixmap, QShortcut, QKeySequence
from PyQt6.QtWidgets import QApplication, QFileDialog, QSplashScreen

from .canvas_window import CanvasOverlayWindow, paint_stroke
from .classroom_tools import (
    BottomToolsDock,
    ClassroomTimerWidget,
    QrShareDialog,
    ScreenSnipOverlay,
    capture_desktop_pixmap,
)
from .constants import (
    ERASER_SIZES,
    FAV_ICON_FILES,
    GESTURE_ERASER_SIZE,
    INK_DIMENSIONS,
    INK_TO_SHAPE_SIZE,
    PRESET_COLORS,
    TOOLBAR_BORDER_WIDTH,
    TOOLBAR_EXPANDED_BASE_HEIGHT,
    TOOLBAR_ICON_SIZE,
    DrawState,
    GestureDirection,
    PenStyle,
)
from .lesson import LessonManager
from .models import CanvasDocument
from .platform_linux import SingleInstanceGuard
from .settings import (
    AppSettings,
    get_backgrounds_dir,
    get_library_dir,
    get_ui_asset,
)
from .settings_window import SettingsWindow
from .side_arrows import SideArrowWindow
from .toolbar_window import SubMenuPopupWindow, ToolbarWindow


def _load_app_icon() -> QIcon:
    """Build a multi-resolution QIcon from bundled TahtaKalem icon PNGs."""
    icon = QIcon()
    for sz in (16, 24, 32, 48, 64, 128, 256):
        p = get_ui_asset(f"tahta-kalem-{sz}.png")
        if p.exists():
            icon.addFile(str(p))
    if icon.isNull():
        fallback = get_ui_asset("tahta-kalem.png")
        if fallback.exists():
            icon.addFile(str(fallback))
    return icon


class TahtaKalemApp(QObject):
    """Top-level controller implementing the full TahtaKalem state machine."""

    def __init__(
        self,
        qt_app: QApplication,
        settings: Optional[AppSettings] = None,
        work_area: Optional[QRect] = None,
        show_splash: bool = True,
    ) -> None:
        super().__init__()
        self.qt_app = qt_app
        self.settings = settings if settings is not None else AppSettings.load()
        self.lesson = LessonManager()
        self.doc = self.lesson.current_page.doc

        # Resolve screen work area
        if work_area is not None:
            self.work_area = QRect(work_area)
        else:
            screen = qt_app.primaryScreen()
            self.work_area = screen.availableGeometry() if screen is not None else QRect(0, 0, 1366, 768)

        # Core tool state initialized from saved settings
        self.pen_style: PenStyle = (
            PenStyle(self.settings.pen_style) if self.settings.pen_style in (0, 1, 2) else PenStyle.STYLOGRAPH
        )
        self.active_tab: PenStyle = self.pen_style
        self.color_no: int = self.settings.color_no
        self.ink_size: int = max(1, min(6, self.settings.ink_size))
        self.ink_color = self.settings.ink_color
        self.draw_state: DrawState = DrawState.PEN
        self.draw_state_before_action: DrawState = DrawState.PEN
        self.is_nopen: bool = False
        self.is_minimized: bool = True
        self.favourites: list[str] = [f for f in self.settings.favourites if f in FAV_ICON_FILES]
        self.last_browsed_category: str = ""
        self.last_browsed_dir: str = ""

        # desktop
        self.canvas = CanvasOverlayWindow(self.doc)
        self.canvas.setWindowTitle("TahtaKalem")
        self.canvas.smart_shape_enabled = self.settings.smart_shape_enabled
        self.toolbar = ToolbarWindow(self.work_area)
        self.submenu = SubMenuPopupWindow()
        self.settings_win = SettingsWindow(self.settings)
        self.arrow_left = SideArrowWindow("left", self.work_area)
        self.arrow_right = SideArrowWindow("right", self.work_area)
        self.dock = BottomToolsDock(self.work_area, lang=self.settings.language)
        self.timer_win = ClassroomTimerWidget(lang=self.settings.language)
        self.qr_dialog = QrShareDialog(lang=self.settings.language)
        self.snip_overlay = ScreenSnipOverlay()

        self._autosave_timer = QTimer(self)
        self._autosave_timer.setSingleShot(True)
        self._autosave_timer.setInterval(3000)
        self._autosave_timer.timeout.connect(self._run_autosave)

        app_icon = _load_app_icon()
        if not app_icon.isNull():
            self.qt_app.setWindowIcon(app_icon)
            self.canvas.setWindowIcon(app_icon)
            self.toolbar.setWindowIcon(app_icon)
            self.settings_win.setWindowIcon(app_icon)

        self._wire_signals()
        self._apply_pen_attributes()
        self._apply_window_geometry()
        self._position_toolbar_at_startup()
        self._sync_all_views()

        # Optional splash screen (optional startup splash)
        self._splash: Optional[QSplashScreen] = None
        if show_splash:
            sp_pm = QPixmap(str(get_ui_asset("splashscreen1.png")))
            if not sp_pm.isNull():
                self._splash = QSplashScreen(sp_pm, Qt.WindowType.WindowStaysOnTopHint)
                self._splash.show()
                QTimer.singleShot(450, self._close_splash)

    def _close_splash(self) -> None:
        if self._splash is not None:
            self._splash.close()
            self._splash = None

    def show(self) -> None:
        """Start visible in authentic minimized click-through state (ready on desktop)."""
        self.canvas.setGeometry(self.work_area)
        self.canvas.show()
        self.canvas.set_click_through(True)
        self.canvas.set_show_frame(False)

        self.toolbar.set_minimized(True)
        self.toolbar.show()
        self.toolbar.raise_()

        self.arrow_left.set_arrow_enabled(self.settings.is_side_arrows_enabled)
        self.arrow_right.set_arrow_enabled(self.settings.is_side_arrows_enabled)
        self._sync_all_views()

    def _apply_window_geometry(self) -> None:
        self.canvas.setGeometry(self.work_area)
        self.toolbar.set_work_area(self.work_area)
        self.arrow_left.reposition(self.work_area)
        self.arrow_right.reposition(self.work_area)
        self.dock.reposition(self.work_area)

    def _position_toolbar_at_startup(self) -> None:
        wa = self.work_area
        if self.settings.is_startup_position_default:
            left = wa.left() + 8
            expanded_h = TOOLBAR_EXPANDED_BASE_HEIGHT + len(self.favourites) * TOOLBAR_ICON_SIZE
            top = wa.top() + round((wa.height() - expanded_h) / 3.0)
        else:
            left = max(wa.left(), min(wa.left() + wa.width() - TOOLBAR_BORDER_WIDTH, self.settings.left))
            top = max(wa.top(), min(wa.top() + wa.height() - self.toolbar.border_height, self.settings.top))
        self.toolbar.move_border_to(left, top)

    def _wire_signals(self) -> None:
        # Canvas signals
        self.canvas.canvas_clicked.connect(self.collapse_submenus)
        self.canvas.document_changed.connect(self._on_document_changed)
        self.canvas.curtain_placed.connect(self._on_curtain_placed)
        self.canvas.gesture_activated.connect(self._on_gesture_activated)
        self.canvas.short_gesture_summon.connect(self._on_short_gesture_summon)
        self.canvas.window_closed.connect(self.close_application)

        # Bottom v2.0 tools & multi-page dock signals
        self.dock.prev_page_clicked.connect(self.prev_page)
        self.dock.next_page_clicked.connect(self.next_page)
        self.dock.add_page_clicked.connect(self.add_page)
        self.dock.delete_page_clicked.connect(self.delete_page)
        self.dock.ruler_toggled.connect(self.toggle_ruler)
        self.dock.protractor_toggled.connect(self.toggle_protractor)
        self.dock.compass_toggled.connect(self.toggle_compass)
        self.dock.smart_shape_toggled.connect(self.toggle_smart_shape)
        self.dock.laser_toggled.connect(self.toggle_laser)
        self.dock.snip_clicked.connect(self.start_screen_snip)
        self.dock.timer_toggled.connect(self.toggle_timer)
        self.dock.vector_paper_selected.connect(self.set_vector_paper)
        self.dock.custom_bg_requested.connect(self.activate_background_paper)
        self.dock.save_lesson_requested.connect(self.save_lesson_file)
        self.dock.open_lesson_requested.connect(self.open_lesson_file)
        self.dock.export_pdf_requested.connect(self.export_lesson_pdf)
        self.dock.export_png_requested.connect(self.export_page_png)
        self.dock.qr_share_clicked.connect(self.open_qr_share)
        self.snip_overlay.snip_completed.connect(self._on_snip_completed)
        self.snip_overlay.snip_cancelled.connect(self._on_snip_cancelled)

        # Toolbar signals
        self.toolbar.hand_pen_clicked.connect(self.toggle_minimize)
        self.toolbar.pen_clicked.connect(self.on_pen_button_clicked)
        self.toolbar.eraser_clicked.connect(self.on_eraser_button_clicked)
        self.toolbar.shape_clicked.connect(self.on_shape_button_clicked)
        self.toolbar.settings_clicked.connect(self.on_settings_clicked)
        self.toolbar.close_clicked.connect(self.on_close_clicked)
        self.toolbar.fav_clicked.connect(self.execute_favourite)
        self.toolbar.fav_removed.connect(self.remove_favourite)
        self.toolbar.drag_started.connect(self.collapse_submenus)

        # Submenu signals
        self.submenu.pen_tab_selected.connect(self.on_pen_tab_selected)
        self.submenu.pen_color_selected.connect(self.on_pen_color_selected)
        self.submenu.pen_color_selector_requested.connect(self.show_color_selector)
        self.submenu.pen_nopen_selected.connect(self.activate_nopen)
        self.submenu.pen_size_selected.connect(self.on_pen_size_selected)
        self.submenu.cartela_color_selected.connect(self.select_color_from_cartela)

        self.submenu.undo_requested.connect(self.undo)
        self.submenu.redo_requested.connect(self.redo)
        self.submenu.curtain_requested.connect(self.toggle_curtain)
        self.submenu.eraser_selected.connect(self.activate_eraser_preset)

        self.submenu.shape_selected.connect(self.activate_shape)
        self.submenu.library_requested.connect(self.activate_library)
        self.submenu.background_requested.connect(self.activate_background_paper)

        self.submenu.close_confirmed.connect(self.close_with_fade)
        self.submenu.add_favourite_requested.connect(self.add_favourite)

        # Side arrows
        self.arrow_left.clicked.connect(self._on_side_arrow_clicked)
        self.arrow_right.clicked.connect(self._on_side_arrow_clicked)

        # Settings window signals
        self.settings_win.save_current_pen_requested.connect(self._save_current_pen_setting)
        self.settings_win.reset_default_pen_requested.connect(self._reset_default_pen_setting)
        self.settings_win.save_current_position_requested.connect(self._save_current_position_setting)
        self.settings_win.reset_default_position_requested.connect(self._reset_default_position_setting)
        self.settings_win.save_favourites_requested.connect(self._save_favourites_setting)
        self.settings_win.reset_default_favourites_requested.connect(self._reset_default_favourites_setting)
        self.settings_win.settings_changed.connect(self._on_settings_updated)

        # Helpful keyboard shortcuts on canvas & toolbar
        for w in (self.canvas, self.toolbar):
            QShortcut(QKeySequence("Ctrl+Z"), w).activated.connect(self.undo)
            QShortcut(QKeySequence("Ctrl+Y"), w).activated.connect(self.redo)
            QShortcut(QKeySequence("Ctrl+Shift+Z"), w).activated.connect(self.redo)
            QShortcut(QKeySequence("PageUp"), w).activated.connect(self.prev_page)
            QShortcut(QKeySequence("PageDown"), w).activated.connect(self.next_page)
            QShortcut(QKeySequence("Ctrl+S"), w).activated.connect(self.save_lesson_file)
            QShortcut(QKeySequence("Ctrl+E"), w).activated.connect(self.export_lesson_pdf)
            QShortcut(QKeySequence("Escape"), w).activated.connect(self._on_escape)

    def _on_escape(self) -> None:
        self.canvas.cancel_triangle()
        self.collapse_submenus()
        if self.settings_win.isVisible():
            self.settings_win.hide()
        if self.qr_dialog.isVisible():
            self.qr_dialog.stop_and_hide()

    def _on_document_changed(self) -> None:
        self._sync_all_views()
        if self.settings.autosave_enabled:
            self._autosave_timer.start()

    def _run_autosave(self) -> None:
        if self.settings.autosave_enabled:
            self.lesson.autosave()

    def _apply_pen_attributes(self) -> None:
        w, h = INK_DIMENSIONS[self.pen_style][self.ink_size]
        self.canvas.pen_style = self.pen_style
        self.canvas.ink_color = self.ink_color
        self.canvas.ink_width = w
        self.canvas.ink_height = h
        self.canvas.shape_size = INK_TO_SHAPE_SIZE[self.ink_size]
        self.canvas.is_gesture_enabled = self.settings.is_gesture_enabled
        self.canvas.is_short_gesture_enabled = self.settings.is_short_gesture_enabled

    def _sync_all_views(self) -> None:
        self.canvas.draw_state = self.draw_state
        self._apply_pen_attributes()
        self.canvas.update_cursor_for_state()
        self.toolbar.sync_state(
            draw_state=self.draw_state,
            pen_style=self.pen_style,
            color_no=self.color_no,
            is_nopen=self.is_nopen,
            can_undo=self.doc.can_undo,
            can_redo=self.doc.can_redo,
            favourites=self.favourites,
        )
        if self.submenu.isVisible():
            self.submenu.can_undo = self.doc.can_undo
            self.submenu.can_redo = self.doc.can_redo
            self.submenu.ink_size = self.ink_size
            self.submenu.active_tab = self.active_tab
            self.submenu.update()
        self.dock.sync_state(
            page_idx=self.lesson.current_index,
            page_count=self.lesson.page_count,
            ruler_on=self.canvas.ruler.visible,
            protractor_on=self.canvas.protractor.visible,
            compass_on=self.canvas.compass.visible,
            smart_on=self.canvas.smart_shape_enabled,
            laser_on=(self.draw_state == DrawState.LASER),
            timer_on=self.timer_win.isVisible(),
        )
        self.canvas.update()
        self._raise_chrome()

    def _raise_chrome(self) -> None:
        """Keep toolbar, dock, submenus, arrows, timer, QR, and settings above canvas."""
        if self.arrow_left.isVisible():
            self.arrow_left.raise_()
        if self.arrow_right.isVisible():
            self.arrow_right.raise_()
        if self.dock.isVisible():
            self.dock.raise_()
        if self.toolbar.isVisible():
            self.toolbar.raise_()
        if self.submenu.isVisible():
            self.submenu.raise_()
        if self.timer_win.isVisible():
            self.timer_win.raise_()
        if self.qr_dialog.isVisible():
            self.qr_dialog.raise_()
        if self.settings_win.isVisible():
            self.settings_win.raise_()

    def collapse_submenus(self) -> None:
        if self.submenu.isVisible():
            self.submenu.hide_submenu()

    # --- Minimize / Expand (Hand <-> Pen) ---

    def toggle_minimize(self) -> None:
        if self.is_minimized:
            self.expand()
        else:
            self.minimize()

    def expand(self) -> None:
        if not self.is_minimized:
            return
        self.is_minimized = False
        self._apply_window_geometry()
        self.toolbar.set_minimized(False)
        self.canvas.set_show_frame(True)
        if self.settings.show_bottom_dock:
            self.dock.reposition(self.work_area)
            self.dock.show()
        if self.draw_state == DrawState.PEN and not self.is_nopen:
            self.activate_pen()
        elif self.is_nopen:
            self.canvas.set_click_through(True)
        else:
            self.canvas.set_click_through(False)
        self._sync_all_views()

    def minimize(self, clear: bool = True) -> None:
        if self.is_minimized:
            return
        self.canvas.cancel_triangle()
        self.collapse_submenus()
        if self.settings_win.isVisible():
            self.settings_win.hide()
        if self.dock.isVisible():
            self.dock.hide()
        if self.qr_dialog.isVisible():
            self.qr_dialog.stop_and_hide()
        if self.canvas.gesture_visible:
            self.canvas.gesture_visible = False
        self.canvas.clear_gesture_animation()
        if self.canvas.active_lib.visible:
            self.canvas.active_lib.visible = False

        if clear:
            self.clear_canvas()

        self.is_minimized = True
        self.canvas.set_show_frame(False)
        self.canvas.set_click_through(True)
        self.toolbar.set_minimized(True)
        self._sync_all_views()

    def clear_canvas(self) -> None:
        if self.draw_state == DrawState.ERASER:
            self.activate_pen()
        if self.canvas.active_lib.visible:
            self.canvas.active_lib.visible = False
        self.doc.clear_canvas()
        self._sync_all_views()

    # --- Tool Activation ---

    def activate_pen(self) -> None:
        self.canvas.cancel_triangle()
        if self.doc.curtain_selecting:
            self.doc.cancel_curtain_selection()
        prev = self.draw_state
        was_nopen = self.is_nopen
        self.is_nopen = False
        self.draw_state = DrawState.PEN
        self.draw_state_before_action = DrawState.PEN
        self._apply_pen_attributes()
        if not self.is_minimized:
            self.canvas.set_click_through(False)
        if prev != DrawState.PEN or was_nopen:
            self.toolbar.animate_tick()
        self._sync_all_views()

    def activate_nopen(self, style_int: Optional[int] = None) -> None:
        self.canvas.cancel_triangle()
        if self.doc.curtain_selecting:
            self.doc.cancel_curtain_selection()
        if style_int is not None:
            self.pen_style = PenStyle(style_int)
            self.active_tab = self.pen_style
        self.is_nopen = True
        self.draw_state = DrawState.NO_PEN
        self.canvas.set_click_through(True)
        self.collapse_submenus()
        self._sync_all_views()

    def activate_eraser_preset(self, preset: int) -> None:
        w, h = ERASER_SIZES.get(preset, ERASER_SIZES[2])
        self.activate_eraser(w, h)

    def activate_eraser(self, width: int, height: int) -> None:
        self.canvas.cancel_triangle()
        if self.doc.curtain_selecting:
            self.doc.cancel_curtain_selection()
        prev = self.draw_state
        if self.is_nopen:
            self.is_nopen = False
            self.toolbar.animate_pen_fade_in()
        self.draw_state = DrawState.ERASER
        self.canvas.eraser_w = float(width)
        self.canvas.eraser_h = float(height)
        if not self.is_minimized:
            self.canvas.set_click_through(False)
        self.collapse_submenus()
        if prev != DrawState.ERASER:
            self.toolbar.animate_tick()
        self._sync_all_views()

    def activate_shape(self, state_int: int) -> None:
        self.canvas.cancel_triangle()
        if self.doc.curtain_selecting:
            self.doc.cancel_curtain_selection()
        prev = self.draw_state
        if self.is_nopen:
            self.is_nopen = False
            self.toolbar.animate_pen_fade_in()
        self.draw_state = DrawState(state_int)
        self.draw_state_before_action = self.draw_state
        if not self.is_minimized:
            self.canvas.set_click_through(False)
        self.collapse_submenus()
        if prev not in (
            DrawState.LINE,
            DrawState.DASH_LINE,
            DrawState.ARROW,
            DrawState.RECTANGLE,
            DrawState.ELLIPSE,
            DrawState.TRIANGLE,
        ):
            self.toolbar.animate_tick()
        self._sync_all_views()

    def change_color(self, color_no: int) -> None:
        self.color_no = color_no
        self.ink_color = PRESET_COLORS[self.pen_style][color_no]
        self._apply_pen_attributes()

    # --- Toolbar Button Handlers ---

    def _open_or_toggle_submenu(self, kind: str) -> None:
        self.canvas.cancel_triangle()
        if self.submenu.isVisible() and self.submenu.kind == kind:
            self.collapse_submenus()
            return
        self.collapse_submenus()
        is_left = self.toolbar.should_open_submenu_left()
        self.submenu.show_submenu(
            kind=kind,
            anchor_rect=self.toolbar.border_screen_rect,
            is_left=is_left,
            active_tab=self.active_tab,
            ink_size=self.ink_size,
            can_undo=self.doc.can_undo,
            can_redo=self.doc.can_redo,
        )

    def on_pen_button_clicked(self) -> None:
        self.active_tab = self.pen_style
        if self.draw_state != DrawState.PEN and not self.is_nopen:
            self.activate_pen()
        self._open_or_toggle_submenu("pen")

    def on_eraser_button_clicked(self) -> None:
        self._open_or_toggle_submenu("eraser")

    def on_shape_button_clicked(self) -> None:
        self._open_or_toggle_submenu("shape")

    def on_settings_clicked(self) -> None:
        self.collapse_submenus()
        if self.settings_win.isVisible():
            self.settings_win.hide()
        else:
            self.settings_win.show_centered(self.work_area)

    def on_close_clicked(self) -> None:
        self.canvas.cancel_triangle()
        if self.settings.is_close_confirmation_enabled:
            self._open_or_toggle_submenu("close")
        else:
            self.close_with_fade()

    def close_with_fade(self) -> None:
        """Smooth 200 ms fade-out before exiting."""
        self.collapse_submenus()
        self.settings_win.hide()
        self.toolbar.animate_close_fade_out(self.close_application)

    def on_relaunch_activated(self) -> None:
        """Called when the user clicks TahtaKalem again while it is already running."""
        if not self.canvas.isVisible():
            self.canvas.show()
        if not self.toolbar.isVisible():
            self.toolbar.show()
        if self.is_minimized:
            self.expand()
        else:
            self._raise_chrome()

    def close_application(self) -> None:
        if getattr(self, "_closing", False):
            return
        self._closing = True
        self.collapse_submenus()
        self.settings_win.hide()
        self.dock.hide()
        self.timer_win.hide()
        self.qr_dialog.stop_and_hide()
        self.arrow_left.hide()
        self.arrow_right.hide()
        self.toolbar.hide()
        self.canvas.hide()
        self.qt_app.quit()

    # --- Pen Submenu & Cartela Handlers ---

    def on_pen_tab_selected(self, style_int: int) -> None:
        new_style = PenStyle(style_int)
        changed = new_style != self.active_tab
        self.active_tab = new_style
        if changed and not self.is_nopen:
            self.pen_style = new_style
            if 1 <= self.color_no <= 6:
                self.change_color(self.color_no)
            self.activate_pen()
        self._sync_all_views()

    def on_pen_color_selected(self, style_int: int, color_no: int) -> None:
        self.pen_style = PenStyle(style_int)
        self.active_tab = self.pen_style
        self.change_color(color_no)
        self.activate_pen()
        self.collapse_submenus()

    def show_color_selector(self) -> None:
        is_left = self.toolbar.should_open_submenu_left()
        self.collapse_submenus()
        self.submenu.show_submenu(
            kind="color_selector",
            anchor_rect=self.toolbar.border_screen_rect,
            is_left=is_left,
            active_tab=self.active_tab,
            ink_size=self.ink_size,
            can_undo=self.doc.can_undo,
            can_redo=self.doc.can_redo,
        )

    def select_color_from_cartela(self, r: int, g: int, b: int) -> None:
        self.pen_style = self.active_tab
        self.color_no = 7
        self.ink_color = (255, r, g, b)
        self.activate_pen()
        self.collapse_submenus()

    def on_pen_size_selected(self, size_no: int) -> None:
        self.ink_size = max(1, min(6, size_no))
        self._apply_pen_attributes()
        if self.active_tab == self.pen_style and self.submenu.isVisible():
            self.collapse_submenus()
        self._sync_all_views()

    # --- Undo / Redo / Curtain / Library / Background ---

    def undo(self) -> None:
        if self.canvas.active_lib.visible:
            self.canvas.commit_active_library()
        if self.doc.undo():
            self._sync_all_views()

    def redo(self) -> None:
        if self.canvas.active_lib.visible:
            self.canvas.commit_active_library()
        if self.doc.redo():
            self._sync_all_views()

    def toggle_curtain(self) -> None:
        self.collapse_submenus()
        self.canvas.cancel_triangle()
        if self.canvas.active_lib.visible:
            self.canvas.commit_active_library()
        if self.is_nopen:
            self.is_nopen = False
            self.toolbar.animate_pen_fade_in()
            self.canvas.set_click_through(False)
        selecting = self.doc.start_curtain_selection()
        if selecting:
            if self.draw_state != DrawState.CURTAIN:
                self.draw_state_before_action = self.draw_state
            self.draw_state = DrawState.CURTAIN
            if not self.is_minimized:
                self.canvas.set_click_through(False)
            self.canvas.animate_curtain_selection()
        else:
            if self.draw_state == DrawState.CURTAIN:
                self.draw_state = self.draw_state_before_action
        self._sync_all_views()

    def _on_curtain_placed(self) -> None:
        self.draw_state = self.draw_state_before_action
        self._sync_all_views()

    def activate_background_paper(self, file_path: Optional[str] = None) -> bool:
        self.collapse_submenus()
        if file_path is None:
            start_dir = (
                self.last_browsed_dir
                if self.last_browsed_category == "Arka Plan Sayfaları" and self.last_browsed_dir
                else str(get_backgrounds_dir())
            )
            self.last_browsed_category = "Arka Plan Sayfaları"
            chosen, _ = QFileDialog.getOpenFileName(
                self.canvas,
                "Arka Plan Sayfası Seç",
                start_dir,
                "Resim Dosyaları (*.png *.jpg *.jpeg *.gif *.bmp *.tif)",
            )
            if not chosen:
                return False
            file_path = chosen
            self.last_browsed_dir = str(Path(chosen).parent)

        if self.is_nopen:
            self.is_nopen = False
            self.canvas.set_click_through(False)
        self.doc.add_background_paper(file_path)
        self.canvas.animate_background_fade_in()
        self._sync_all_views()
        return True

    def activate_library(self, file_path: Optional[str] = None) -> bool:
        self.collapse_submenus()
        if self.canvas.active_lib.visible:
            self.canvas.commit_active_library()

        if file_path is None:
            start_dir = (
                self.last_browsed_dir
                if self.last_browsed_category == "Görseller" and self.last_browsed_dir
                else str(get_library_dir())
            )
            self.last_browsed_category = "Görseller"
            chosen, _ = QFileDialog.getOpenFileName(
                self.canvas,
                "Görsel Seç",
                start_dir,
                "Resim Dosyaları (*.png *.jpg *.jpeg *.gif *.bmp *.tif)",
            )
            if not chosen:
                return False
            file_path = chosen
            self.last_browsed_dir = str(Path(chosen).parent)

        if self.is_nopen:
            self.is_nopen = False
            self.canvas.set_click_through(False)
        ok = self.canvas.open_library_image(file_path)
        self._sync_all_views()
        return ok

    # --- Favourites (all 46 tags) ---

    def add_favourite(self, tag: str) -> bool:
        if tag not in FAV_ICON_FILES:
            return False
        if tag in self.favourites:
            return False
        if len(self.favourites) >= self.toolbar.max_favourites_for_screen():
            return False
        self.favourites.append(tag)
        self.toolbar.animate_fav_from(len(self.favourites) - 1)
        self._sync_all_views()
        return True

    def remove_favourite(self, index: int) -> bool:
        self.collapse_submenus()
        if 0 <= index < len(self.favourites):
            self.favourites.pop(index)
            if index < len(self.favourites):
                self.toolbar.animate_fav_from(index)
            self._sync_all_views()
            return True
        return False

    def execute_favourite(self, tag: str) -> None:
        self.collapse_submenus()
        # 1. Pen style + color/colorful/nopen
        pen_prefix_map = {
            "Marker": PenStyle.MARKER,
            "Stylograph": PenStyle.STYLOGRAPH,
            "Highlighter": PenStyle.HIGHLIGHTER,
        }
        for pref, pstyle in pen_prefix_map.items():
            if tag.startswith(pref):
                rest = tag[len(pref):]
                color_map = {
                    "Red": 1,
                    "Blue": 2,
                    "Green": 3,
                    "Orange": 4,
                    "Yellow": 4,
                    "Black": 5,
                    "White": 6,
                }
                if rest in color_map:
                    self.on_pen_color_selected(int(pstyle), color_map[rest])
                    return
                if rest == "ColorFul":
                    self.active_tab = pstyle
                    self.show_color_selector()
                    return
                if rest == "NoPen":
                    self.activate_nopen(int(pstyle))
                    return

        # 2. Pen Sizes
        if tag.startswith("Size") and len(tag) == 5 and tag[4].isdigit():
            self.on_pen_size_selected(int(tag[4]))
            return

        # 3. Eraser submenu commands
        if tag == "Undo":
            self.undo()
            return
        if tag == "Redo":
            self.redo()
            return
        if tag == "Curtain":
            self.toggle_curtain()
            return
        if tag in ("Eraser1", "Eraser2", "Eraser3", "Eraser4"):
            self.activate_eraser_preset(int(tag[-1]))
            return

        # 4. Shape submenu commands
        shape_map = {
            "Line": DrawState.LINE,
            "DashLine": DrawState.DASH_LINE,
            "Arrow": DrawState.ARROW,
            "Rectangle": DrawState.RECTANGLE,
            "Ellipse": DrawState.ELLIPSE,
            "Triangle": DrawState.TRIANGLE,
        }
        if tag in shape_map:
            self.activate_shape(int(shape_map[tag]))
            return
        if tag == "Library":
            self.activate_library()
            return
        if tag == "Background":
            self.activate_background_paper()
            return

    # --- Gesture & Side Arrow Handlers ---

    def _on_gesture_activated(self, direction_int: int) -> None:
        direction = GestureDirection(direction_int)
        if direction == GestureDirection.DOWN:
            if self.draw_state != DrawState.ERASER:
                self.draw_state_before_action = self.draw_state
            self.activate_eraser(*GESTURE_ERASER_SIZE)
            return

        if direction == GestureDirection.LEFT:
            self.change_color(1)  # Red
        elif direction == GestureDirection.RIGHT:
            self.change_color(2)  # Blue
        elif direction == GestureDirection.UP:
            self.change_color(4 if self.pen_style == PenStyle.HIGHLIGHTER else 5)  # Yellow for Highlighter, Black otherwise

        if self.draw_state == DrawState.ERASER and self.draw_state_before_action in (
            DrawState.LINE,
            DrawState.DASH_LINE,
            DrawState.ARROW,
            DrawState.RECTANGLE,
            DrawState.ELLIPSE,
            DrawState.TRIANGLE,
        ):
            self.activate_shape(int(self.draw_state_before_action))
        else:
            self.activate_pen()

    def _on_short_gesture_summon(self, x: float, y: float) -> None:
        self.collapse_submenus()
        self.toolbar.glide_to_point(x, y)

    def _on_side_arrow_clicked(self, side: str) -> None:
        self.collapse_submenus()
        self.toolbar.trigger_side_arrow(side)

    # --- Settings Callbacks ---

    def _save_current_pen_setting(self) -> None:
        self.settings.pen_style = int(self.pen_style)
        self.settings.color_no = self.color_no
        self.settings.ink_size = self.ink_size
        self.settings.ink_color = self.ink_color
        self.settings.save()

    def _reset_default_pen_setting(self) -> None:
        self.settings.reset_default_pen()
        self.settings.save()

    def _save_current_position_setting(self) -> None:
        br = self.toolbar.border_screen_rect
        self.settings.left = br.left()
        self.settings.top = br.top()
        self.settings.is_startup_position_default = False
        self.settings.save()

    def _reset_default_position_setting(self) -> None:
        self.settings.reset_default_position()
        self.settings.save()

    def _save_favourites_setting(self) -> None:
        self.settings.favourites = list(self.favourites)
        self.settings.save()

    def _reset_default_favourites_setting(self) -> None:
        self.settings.reset_default_favourites()
        self.settings.save()
        self.favourites.clear()
        self._sync_all_views()

    # --- v2.0 Multi-Page, Vector Paper, Classroom Tools, Lesson & QR Sharing ---

    def _bind_current_page(self) -> None:
        if self.canvas.active_lib.visible:
            self.canvas.commit_active_library()
        self.canvas.cancel_triangle()
        page = self.lesson.current_page
        self.doc = page.doc
        self.canvas.doc = page.doc
        self.canvas.vector_paper = page.vector_paper
        self._sync_all_views()

    def add_page(self) -> None:
        if self.canvas.active_lib.visible:
            self.canvas.commit_active_library()
        self.lesson.add_page(inherit_paper=True)
        self._bind_current_page()

    def prev_page(self) -> None:
        if self.lesson.prev_page():
            self._bind_current_page()

    def next_page(self) -> None:
        if self.lesson.next_page():
            self._bind_current_page()

    def delete_page(self) -> None:
        self.lesson.delete_current_page()
        self._bind_current_page()

    def set_vector_paper(self, paper_id: str) -> None:
        self.lesson.current_page.vector_paper = paper_id
        self.canvas.vector_paper = paper_id
        self._on_document_changed()

    def toggle_ruler(self) -> None:
        self.canvas.ruler.visible = not self.canvas.ruler.visible
        if self.canvas.ruler.visible:
            self.canvas.ruler.cx = self.work_area.width() * 0.5
            self.canvas.ruler.cy = self.work_area.height() * 0.48
        self._sync_all_views()

    def toggle_protractor(self) -> None:
        self.canvas.protractor.visible = not self.canvas.protractor.visible
        if self.canvas.protractor.visible:
            self.canvas.protractor.cx = self.work_area.width() * 0.5
            self.canvas.protractor.cy = self.work_area.height() * 0.58
        self._sync_all_views()

    def toggle_compass(self) -> None:
        self.canvas.compass.visible = not self.canvas.compass.visible
        if self.canvas.compass.visible:
            self.canvas.compass.cx = self.work_area.width() * 0.5
            self.canvas.compass.cy = self.work_area.height() * 0.5
        self._sync_all_views()

    def toggle_smart_shape(self) -> None:
        self.canvas.smart_shape_enabled = not self.canvas.smart_shape_enabled
        self._sync_all_views()

    def toggle_laser(self) -> None:
        if self.draw_state == DrawState.LASER:
            self.activate_pen()
        else:
            self.canvas.cancel_triangle()
            self.is_nopen = False
            self.draw_state = DrawState.LASER
            if not self.is_minimized:
                self.canvas.set_click_through(False)
            self._sync_all_views()

    def toggle_timer(self) -> None:
        if self.timer_win.isVisible():
            self.timer_win.hide()
        else:
            x = self.work_area.left() + self.work_area.width() - self.timer_win.width() - 24
            y = self.work_area.top() + 24
            self.timer_win.move(x, y)
            self.timer_win.show()
            self.timer_win.raise_()
        self._sync_all_views()

    def start_screen_snip(self) -> None:
        """Temporarily hide board chrome, capture desktop, and open drag-to-crop overlay."""
        self.collapse_submenus()
        was_dock = self.dock.isVisible()
        self._snip_restore_dock = was_dock
        self.canvas.hide()
        self.toolbar.hide()
        self.dock.hide()
        self.arrow_left.hide()
        self.arrow_right.hide()
        QApplication.processEvents()
        QTimer.singleShot(140, self._finish_snip_capture)

    def _finish_snip_capture(self) -> None:
        pm = capture_desktop_pixmap()
        if pm.isNull():
            self._on_snip_cancelled()
            return
        self.snip_overlay.start_snip(pm, self.work_area)

    def _restore_after_snip(self) -> None:
        self.canvas.show()
        self.toolbar.show()
        if getattr(self, "_snip_restore_dock", False) and not self.is_minimized:
            self.dock.show()
        if self.settings.is_side_arrows_enabled:
            self.arrow_left.show()
            self.arrow_right.show()
        self._raise_chrome()

    def _on_snip_completed(self, png_path: str) -> None:
        self._restore_after_snip()
        self.activate_library(png_path)

    def _on_snip_cancelled(self) -> None:
        self._restore_after_snip()
        self._sync_all_views()

    def save_lesson_file(self, file_path: Optional[str] = None) -> bool:
        if self.canvas.active_lib.visible:
            self.canvas.commit_active_library()
        if not file_path:
            chosen, _ = QFileDialog.getSaveFileName(
                self.canvas,
                "Dersi Kaydet",
                str(Path.home() / "ders.tkalem"),
                "TahtaKalem Dersi (*.tkalem)",
            )
            if not chosen:
                return False
            file_path = chosen if chosen.endswith(".tkalem") else f"{chosen}.tkalem"
        self.lesson.save_to_file(Path(file_path))
        return True

    def open_lesson_file(self, file_path: Optional[str] = None) -> bool:
        if not file_path:
            chosen, _ = QFileDialog.getOpenFileName(
                self.canvas,
                "Ders Aç",
                str(Path.home()),
                "TahtaKalem Dersi (*.tkalem)",
            )
            if not chosen:
                return False
            file_path = chosen
        if self.lesson.load_from_file(Path(file_path)):
            self._bind_current_page()
            return True
        return False

    def export_lesson_pdf(self, file_path: Optional[str] = None) -> bool:
        if self.canvas.active_lib.visible:
            self.canvas.commit_active_library()
        if not file_path:
            chosen, _ = QFileDialog.getSaveFileName(
                self.canvas,
                "PDF Olarak Kaydet",
                str(Path.home() / "TahtaKalem-Ders.pdf"),
                "PDF Dosyası (*.pdf)",
            )
            if not chosen:
                return False
            file_path = chosen if chosen.endswith(".pdf") else f"{chosen}.pdf"
        self.lesson.export_pdf(Path(file_path), (self.work_area.width(), self.work_area.height()), paint_stroke)
        return True

    def export_page_png(self, file_path: Optional[str] = None) -> bool:
        if self.canvas.active_lib.visible:
            self.canvas.commit_active_library()
        if not file_path:
            chosen, _ = QFileDialog.getSaveFileName(
                self.canvas,
                "Sayfayı PNG Olarak Kaydet",
                str(Path.home() / f"sayfa-{self.lesson.current_index + 1}.png"),
                "PNG Görseli (*.png)",
            )
            if not chosen:
                return False
            file_path = chosen if chosen.endswith(".png") else f"{chosen}.png"
        png = self.lesson.export_page_png_bytes(
            self.lesson.current_index, (self.work_area.width(), self.work_area.height()), paint_stroke
        )
        Path(file_path).write_bytes(png)
        return True

    def open_qr_share(self) -> str:
        if self.canvas.active_lib.visible:
            self.canvas.commit_active_library()
        sz = (self.work_area.width(), self.work_area.height())
        pdf_bytes = self.lesson.export_pdf_bytes(sz, paint_stroke)
        pngs = [self.lesson.export_page_png_bytes(i, sz, paint_stroke) for i in range(self.lesson.page_count)]
        return self.qr_dialog.start_sharing(pdf_bytes, pngs, self.work_area, lang=self.settings.language)

    def _on_settings_updated(self) -> None:
        self.arrow_left.set_arrow_enabled(self.settings.is_side_arrows_enabled)
        self.arrow_right.set_arrow_enabled(self.settings.is_side_arrows_enabled)
        self.canvas.smart_shape_enabled = self.settings.smart_shape_enabled
        self.dock.set_language(self.settings.language)
        self.timer_win.set_language(self.settings.language)
        if not self.is_minimized:
            self.dock.setVisible(self.settings.show_bottom_dock)
        self._sync_all_views()


def main(argv: Optional[list[str]] = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)

    # /PreLoad or --preload (fast-exit preload mode)
    if "/PreLoad" in args or "--preload" in args:
        return 0

    # Use "tahta-kalem" as argv[0] / applicationName / desktopFileName so X11 WM_CLASS
    # and Wayland app_id match tahta-kalem.desktop (showing the real TahtaKalem icon in taskbars).
    qt_argv = ["tahta-kalem", *args]
    qt_app = QApplication(qt_argv)
    qt_app.setApplicationName("tahta-kalem")
    qt_app.setApplicationDisplayName("TahtaKalem")
    qt_app.setDesktopFileName("tahta-kalem")
    qt_app.setQuitOnLastWindowClosed(False)

    guard: Optional[SingleInstanceGuard] = None
    if "--allow-multiple" not in args:
        guard = SingleInstanceGuard()
        if not guard.acquire():
            return 0

    controller = TahtaKalemApp(qt_app, show_splash=("--no-splash" not in args))
    if guard is not None:
        guard.set_activation_callback(controller.on_relaunch_activated)
    controller.show()

    if "--expanded" in args:
        controller.expand()

    # Open .tkalem lesson file if passed on CLI
    for arg in args:
        if arg.endswith(".tkalem") and Path(arg).exists():
            controller.open_lesson_file(arg)
            controller.expand()
            break

    exit_code = qt_app.exec()
    if guard is not None:
        guard.release()
    return exit_code

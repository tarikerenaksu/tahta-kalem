"""Settings Window (458 x 284 layout & all 8 sections) for TahtaKalem.

Sections:
  - Ayarlar (TahtaKalem Logo, Version & Build)
  - Başlangıç Kalemi (Starting Pen + 800 ms button feedback)
  - Başlangıç Konumu (Starting Position with animated 192x108 screen preview)
  - Sık Kullanılanlar (Favourites save/reset)
  - Hızlı Erişim (Animated 2-finger gesture demo + Gestures, Short-Gesture Summon, Side Arrows)
  - Kapatma Onayı (Close confirmation)
  - Otomatik Başlatma (Linux XDG Autostart & PreLoad)
  - Hakkında (Open-source MIT license info, disclaimer, Build & GitHub link)
"""

from __future__ import annotations

import math
import time
from typing import Optional, Tuple

from PyQt6.QtCore import QPropertyAnimation, QRect, QRectF, Qt, QTimer, QUrl, pyqtSignal
from PyQt6.QtGui import QBrush, QColor, QDesktopServices, QFont, QIcon, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import (
    QCheckBox,
    QFrame,
    QGraphicsOpacityEffect,
    QLabel,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QWidget,
)

from . import __version__
from .constants import (
    PEN_STYLE_NAMES,
    WEB_LINK_URL,
    PenStyle,
)
from .platform_linux import overlay_window_flags
from .settings import AppSettings, get_ui_asset

BUILD_ID = f"Build {__version__}-oss (MIT)"
ACCENT_HEX = "#0D9488"
ACCENT_QCOLOR = QColor(0x0D, 0x94, 0x88)


class _CrispCheckBox(QCheckBox):
    """Custom-painted bordered checkbox immune to light-on-light Linux themes."""

    def __init__(self, text: str, parent: QWidget) -> None:
        super().__init__(text, parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._hovered = False

    def enterEvent(self, ev) -> None:  # type: ignore[override]
        self._hovered = True
        self.update()
        super().enterEvent(ev)

    def leaveEvent(self, ev) -> None:  # type: ignore[override]
        self._hovered = False
        self.update()
        super().leaveEvent(ev)

    def paintEvent(self, ev) -> None:  # type: ignore[override]
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        enabled = self.isEnabled()
        checked = self.isChecked()

        box_size = 14
        box_x = 1
        box_y = max(2, (min(self.height(), 20) - box_size) // 2)
        box_rect = QRectF(box_x + 0.5, box_y + 0.5, box_size - 1.0, box_size - 1.0)

        if not enabled:
            border_color = QColor("#B8B8B8")
            fill_color = QColor("#F5F5F5")
            text_color = QColor("#A8A8A8")
            tick_color = QColor("#A0A0A0")
        elif self._hovered:
            border_color = ACCENT_QCOLOR
            fill_color = QColor("#F0FDFA")
            text_color = QColor("#334155")
            tick_color = ACCENT_QCOLOR
        else:
            border_color = QColor("#64748B")
            fill_color = QColor("#FFFFFF")
            text_color = QColor("#334155")
            tick_color = ACCENT_QCOLOR

        p.setPen(QPen(border_color, 1.2))
        p.setBrush(QBrush(fill_color))
        p.drawRoundedRect(box_rect, 2.0, 2.0)

        if checked:
            p.setPen(QPen(tick_color, 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            p.drawLine(QRectF(box_x + 3.0, box_y + 7.2, 0, 0).topLeft(), QRectF(box_x + 5.8, box_y + 10.2, 0, 0).topLeft())
            p.drawLine(QRectF(box_x + 5.8, box_y + 10.2, 0, 0).topLeft(), QRectF(box_x + 11.2, box_y + 3.8, 0, 0).topLeft())

        font = QFont("Sans Serif", 8)
        font.setPixelSize(11)
        p.setFont(font)
        p.setPen(text_color)
        text_rect = QRect(box_x + box_size + 7, 0, self.width() - (box_x + box_size + 7), self.height())
        flags = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextWordWrap
        p.drawText(text_rect, flags, self.text())
        p.end()


class _ColorDot(QWidget):
    """18x18 ellipse showing the saved starting ink color."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setFixedSize(20, 20)
        self._color = QColor(0, 0, 157)

    def set_argb(self, argb: Tuple[int, int, int, int]) -> None:
        a, r, g, b = argb
        self._color = QColor(r, g, b, a)
        self.update()

    def paintEvent(self, ev) -> None:  # type: ignore[override]
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setPen(QPen(QColor(180, 180, 180), 1.0))
        p.setBrush(self._color)
        p.drawEllipse(1, 1, 18, 18)
        p.end()


class _ScreenPreview(QWidget):
    """192x108 screen preview rectangle with smooth animated mini-menu position transition."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setFixedSize(192, 108)
        self._mini_pm = QPixmap(str(get_ui_asset("minimainmenu.png")))
        self._mini_x: float = 2.0
        self._mini_y: float = 27.0
        self._target_x: float = 2.0
        self._target_y: float = 27.0
        self._start_x: float = 2.0
        self._start_y: float = 27.0
        self._anim_t0: float = 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._tick)

    def set_menu_preview(self, is_default: bool, left: int, top: int, screen_w: int, screen_h: int, animate: bool = False) -> None:
        if is_default or screen_w <= 0 or screen_h <= 0:
            tx = 2.0
            ty = float(round((108 - 32) / 3.0) + 2)
        else:
            tx = float(max(2, min(192 - 9, round(left * 192.0 / screen_w))))
            ty = float(max(2, min(108 - 34, round(top * 108.0 / screen_h))))
        if animate and (abs(tx - self._mini_x) > 0.5 or abs(ty - self._mini_y) > 0.5):
            self._start_x, self._start_y = self._mini_x, self._mini_y
            self._target_x, self._target_y = tx, ty
            self._anim_t0 = time.monotonic() * 1000.0
            self._timer.start()
        else:
            self._timer.stop()
            self._mini_x, self._mini_y = tx, ty
            self._target_x, self._target_y = tx, ty
            self.update()

    def _tick(self) -> None:
        t = min(1.0, (time.monotonic() * 1000.0 - self._anim_t0) / 350.0)
        ease = 1.0 - (1.0 - t) ** 3
        self._mini_x = self._start_x + (self._target_x - self._start_x) * ease
        self._mini_y = self._start_y + (self._target_y - self._start_y) * ease
        if t >= 1.0:
            self._timer.stop()
        self.update()

    def paintEvent(self, ev) -> None:  # type: ignore[override]
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.fillRect(self.rect(), QColor(255, 255, 255))
        p.setPen(QPen(ACCENT_QCOLOR, 1.5))
        p.drawRect(1, 1, self.width() - 2, self.height() - 2)
        if not self._mini_pm.isNull():
            p.drawPixmap(int(round(self._mini_x)), int(round(self._mini_y)), 7, 32, self._mini_pm)
        p.end()


class _SpeedAccessPreview(QWidget):
    """192x108 animated preview box for Hızlı Erişim showing 2-finger gesture swipe."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setFixedSize(192, 108)
        self._ell_pm = QPixmap(str(get_ui_asset("settingsgestureellipse.png")))
        self._hand_pm = QPixmap(str(get_ui_asset("settingsgesturehand2finger.png")))
        self._phase: float = 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(25)
        self._timer.timeout.connect(self._tick)

    def start_demo(self) -> None:
        if not self._timer.isActive():
            self._timer.start()

    def stop_demo(self) -> None:
        self._timer.stop()

    def _tick(self) -> None:
        self._phase = (self._phase + 0.022) % 1.0
        self.update()

    def paintEvent(self, ev) -> None:  # type: ignore[override]
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        p.fillRect(self.rect(), QColor(255, 255, 255))
        p.setPen(QPen(ACCENT_QCOLOR, 1.2))
        p.drawRect(1, 1, self.width() - 2, self.height() - 2)

        swipe = 0.5 - 0.5 * math.cos(self._phase * 2.0 * math.pi)
        ell_opacity = 0.35 + 0.65 * swipe
        hand_dy = round(swipe * 14.0)

        if not self._ell_pm.isNull():
            p.save()
            p.setOpacity(ell_opacity)
            p.drawPixmap(16, 22, 63, 58, self._ell_pm)
            p.restore()
        if not self._hand_pm.isNull():
            p.drawPixmap(104, 12 + hand_dy, 60, 75, self._hand_pm)
        p.end()


class SettingsWindow(QWidget):
    """Settings dialog (458 x 284) for TahtaKalem."""

    save_current_pen_requested = pyqtSignal()
    reset_default_pen_requested = pyqtSignal()
    save_current_position_requested = pyqtSignal()
    reset_default_position_requested = pyqtSignal()
    save_favourites_requested = pyqtSignal()
    reset_default_favourites_requested = pyqtSignal()
    settings_changed = pyqtSignal()

    def __init__(self, settings: AppSettings) -> None:
        super().__init__(None, overlay_window_flags(is_tool=True))
        self.settings = settings
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedSize(466, 292)

        self._work_area = QRect(0, 0, 1920, 1080)
        self._container = QFrame(self)
        self._container.setGeometry(4, 4, 458, 284)
        self._container.setObjectName("settingsRoot")
        self._container.setStyleSheet(
            "QFrame#settingsRoot {"
            "  background-color: #FFFFFF;"
            f"  border: 2px solid {ACCENT_HEX};"
            "  border-radius: 6px;"
            "}"
        )

        # Close X icon at (432, 3, 21, 21)
        self._btn_close = QPushButton(self._container)
        self._btn_close.setGeometry(432, 3, 21, 21)
        self._btn_close.setStyleSheet("QPushButton { border: none; background: transparent; }")
        self._btn_close.setCursor(Qt.CursorShape.PointingHandCursor)
        close_pm = QPixmap(str(get_ui_asset("close.png")))
        if not close_pm.isNull():
            self._btn_close.setIcon(QIcon(close_pm))
            self._btn_close.setIconSize(close_pm.size())
        else:
            self._btn_close.setText("X")
        self._btn_close.clicked.connect(self.hide)

        # Vertical accent divider
        divider = QFrame(self._container)
        divider.setGeometry(130, 24, 1, 235)
        divider.setStyleSheet(f"background-color: {ACCENT_HEX}; border: none;")

        # Left navigation buttons
        self._nav_buttons: list[QPushButton] = []
        nav_items = [
            ("Ayarlar", 30, True, 5),
            ("Başlangıç Kalemi", 54, False, 15),
            ("Başlangıç Konumu", 78, False, 15),
            ("Sık Kullanılanlar", 102, False, 15),
            ("Hızlı Erişim", 126, False, 15),
            ("Kapatma Onayı", 150, False, 15),
            ("Otomatik Başlatma", 174, False, 15),
            ("Hakkında", 204, True, 5),
        ]
        for idx, (text, y_pos, bold, pad_left) in enumerate(nav_items):
            btn = QPushButton(text, self._container)
            btn.setGeometry(5, y_pos, 125, 22)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setProperty("bold_item", bold)
            btn.setProperty("pad_left", pad_left)
            btn.clicked.connect(lambda _checked=False, i=idx: self.select_page(i))
            self._nav_buttons.append(btn)

        # Right side stacked pages
        self._stack = QStackedWidget(self._container)
        self._stack.setGeometry(132, 24, 322, 256)
        self._stack.setStyleSheet("background: transparent;")

        # Non-nested fade animations (compatible with X11/Wayland with zero Qt warnings)
        self._open_anim: Optional[QPropertyAnimation] = None
        self._tab_fx: Optional[QGraphicsOpacityEffect] = None
        self._tab_anim: Optional[QPropertyAnimation] = None
        self._btn_flash_anim: Optional[QPropertyAnimation] = None
        self._btn_flash_target: Optional[QPushButton] = None

        self._build_page_logo()
        self._build_page_starting_pen()
        self._build_page_starting_position()
        self._build_page_favourites()
        self._build_page_speed_access()
        self._build_page_close_confirmation()
        self._build_page_autostart()
        self._build_page_about()

        self.select_page(0, animate=False)

    def _action_btn(self, parent: QWidget, text: str, x: int, y: int, w: int = 150, h: int = 25) -> QPushButton:
        btn = QPushButton(text, parent)
        btn.setGeometry(x, y, w, h)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setStyleSheet(
            "QPushButton {"
            f"  color: {ACCENT_HEX};"
            "  background-color: #FFFFFF;"
            "  border: 1px solid #CBD5E1;"
            "  border-radius: 3px;"
            "  font-size: 11px;"
            "}"
            f"QPushButton:hover {{ background-color: #F0FDFA; border-color: {ACCENT_HEX}; }}"
        )
        return btn

    def _flash_button(self, btn: QPushButton) -> None:
        self._clear_tab_effect()
        if self._btn_flash_target is not None:
            self._btn_flash_target.setGraphicsEffect(None)
        fx = QGraphicsOpacityEffect(btn)
        btn.setGraphicsEffect(fx)
        self._btn_flash_target = btn
        anim = QPropertyAnimation(fx, b"opacity", self)
        anim.setDuration(800)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.finished.connect(lambda: self._clear_btn_flash(btn))
        self._btn_flash_anim = anim
        anim.start()

    def _clear_btn_flash(self, btn: QPushButton) -> None:
        if self._btn_flash_target is btn:
            btn.setGraphicsEffect(None)
            self._btn_flash_target = None

    def _clear_tab_effect(self) -> None:
        if self._tab_anim is not None:
            self._tab_anim.stop()
            self._tab_anim = None
        if self._tab_fx is not None:
            self._stack.setGraphicsEffect(None)
            self._tab_fx = None

    def _build_page_logo(self) -> None:
        page = QWidget()
        logo_lbl = QLabel(page)
        logo_lbl.setGeometry(36, 36, 243, 57)
        pm = QPixmap(str(get_ui_asset("tahtakalem_logo_wide.png")))
        if not pm.isNull():
            logo_lbl.setPixmap(pm.scaled(243, 57, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))

        self._lbl_brand = QLabel("TahtaKalem — Açık Kaynak", page)
        self._lbl_brand.setGeometry(36, 104, 244, 22)
        self._lbl_brand.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._lbl_brand.setStyleSheet(f"color: {ACCENT_HEX}; font-weight: bold; font-size: 12px;")

        ver = QLabel("Sürüm 2.0 • Linux / Pardus", page)
        ver.setGeometry(46, 127, 224, 20)
        ver.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ver.setStyleSheet("color: #334155; font-weight: bold; font-size: 11px;")

        bld = QLabel(BUILD_ID, page)
        bld.setGeometry(30, 150, 256, 18)
        bld.setAlignment(Qt.AlignmentFlag.AlignCenter)
        bld.setStyleSheet("color: #64748B; font-size: 10px;")

        self._btn_lang = self._action_btn(page, "Dil: Türkçe (TR)", 82, 182, 152, 24)
        self._btn_lang.clicked.connect(self._on_toggle_language)

        self._stack.addWidget(page)

    def _build_page_starting_pen(self) -> None:
        page = QWidget()
        self._lbl_pen_type = QLabel("Kesik Uçlu Kalem", page)
        self._lbl_pen_type.setGeometry(99, 15, 160, 22)
        self._lbl_pen_type.setStyleSheet("color: #334155; font-size: 12px;")

        self._lbl_ink_size = QLabel("Boyut : 3", page)
        self._lbl_ink_size.setGeometry(99, 40, 140, 22)
        self._lbl_ink_size.setStyleSheet("color: #334155; font-size: 12px;")

        lbl_color = QLabel("Renk :", page)
        lbl_color.setGeometry(99, 65, 42, 22)
        lbl_color.setStyleSheet("color: #334155; font-size: 12px;")

        self._color_dot = _ColorDot(page)
        self._color_dot.move(144, 65)

        self._btn_save_pen = self._action_btn(page, "Geçerli Kalemi Kaydet", 80, 109)
        self._btn_save_pen.clicked.connect(self._on_save_pen)
        self._btn_def_pen = self._action_btn(page, "Varsayılan", 80, 142)
        self._btn_def_pen.clicked.connect(self._on_reset_pen)

        self._stack.addWidget(page)

    def _build_page_starting_position(self) -> None:
        page = QWidget()
        self._screen_preview = _ScreenPreview(page)
        self._screen_preview.move(59, 6)

        self._btn_save_pos = self._action_btn(page, "Geçerli Konumu Kaydet", 80, 122)
        self._btn_save_pos.clicked.connect(self._on_save_pos)
        self._btn_def_pos = self._action_btn(page, "Varsayılan", 80, 155)
        self._btn_def_pos.clicked.connect(self._on_reset_pos)
        self._stack.addWidget(page)

    def _build_page_favourites(self) -> None:
        page = QWidget()
        info = QLabel(
            "• Sık kullandığınız komutları ana menüye eklemek için üzerine uzun basın veya sağ tıklayın.\n\n"
            "• Komutu ana menüden kaldırmak için üzerine uzun basın veya sağ tıklayın.",
            page,
        )
        info.setGeometry(14, 6, 290, 96)
        info.setWordWrap(True)
        info.setStyleSheet("color: #334155; font-size: 11px;")

        self._btn_save_fav = self._action_btn(page, "Geçerli Sıralamayı Kaydet", 80, 109)
        self._btn_save_fav.clicked.connect(self._on_save_favs)
        self._btn_def_fav = self._action_btn(page, "Varsayılan", 80, 142)
        self._btn_def_fav.clicked.connect(self._on_reset_favs)
        self._stack.addWidget(page)

    def _build_page_speed_access(self) -> None:
        page = QWidget()
        self._speed_preview = _SpeedAccessPreview(page)
        self._speed_preview.move(59, 6)

        self._chk_gesture = _CrispCheckBox("Çift parmakla çekince hızlı erişim menüsünü aç.", page)
        self._chk_gesture.setGeometry(15, 132, 300, 22)
        self._chk_gesture.clicked.connect(self._on_speed_access_changed)

        self._chk_short_gesture = _CrispCheckBox("Kısa çekince programı yanıma getir.", page)
        self._chk_short_gesture.setGeometry(35, 158, 280, 22)
        self._chk_short_gesture.clicked.connect(self._on_speed_access_changed)

        self._chk_side_arrows = _CrispCheckBox("Ekran alt kenarlarında çağırma oklarını göster.", page)
        self._chk_side_arrows.setGeometry(15, 186, 300, 22)
        self._chk_side_arrows.clicked.connect(self._on_speed_access_changed)

        self._chk_bottom_dock = _CrispCheckBox("Alt sayfa ve etkileşimli araç çubuğunu göster.", page)
        self._chk_bottom_dock.setGeometry(15, 212, 300, 22)
        self._chk_bottom_dock.clicked.connect(self._on_speed_access_changed)

        self._stack.addWidget(page)

    def _build_page_close_confirmation(self) -> None:
        page = QWidget()
        self._chk_close_confirm = _CrispCheckBox("Programı kapatırken onay iste.", page)
        self._chk_close_confirm.setGeometry(15, 40, 280, 24)
        self._chk_close_confirm.clicked.connect(self._on_close_confirm_changed)
        self._stack.addWidget(page)

    def _build_page_autostart(self) -> None:
        page = QWidget()
        self._chk_autostart = _CrispCheckBox("Sistem açılışında otomatik başlat", page)
        self._chk_autostart.setGeometry(15, 40, 280, 24)
        self._chk_autostart.clicked.connect(self._on_autostart_changed)

        self._chk_preload = _CrispCheckBox(
            "Sistem açılışında ön yükleme yap.\n(Düşük donanımlı tahtalar için önerilir.)",
            page,
        )
        self._chk_preload.setGeometry(15, 70, 290, 42)
        self._chk_preload.clicked.connect(self._on_preload_changed)

        self._chk_autosave = _CrispCheckBox("Dersleri arka planda otomatik yedekle.", page)
        self._chk_autosave.setGeometry(15, 124, 290, 24)
        self._chk_autosave.clicked.connect(self._on_v2_opts_changed)

        self._chk_smart_shape = _CrispCheckBox("Akıllı şekil tanımayı varsayılan olarak aç.", page)
        self._chk_smart_shape.setGeometry(15, 152, 290, 24)
        self._chk_smart_shape.clicked.connect(self._on_v2_opts_changed)

        self._stack.addWidget(page)

    def _build_page_about(self) -> None:
        page = QWidget()
        scroll = QScrollArea(page)
        scroll.setGeometry(12, 8, 300, 198)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet(
            "QScrollArea { background: transparent; border: none; }"
            "QScrollBar:vertical { width: 5px; background: #F1F5F9; border: none; }"
            "QScrollBar::handle:vertical { background: #99F6E4; border-radius: 2px; min-height: 20px; }"
            "QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; }"
        )

        self._lbl_about_text = QLabel(
            '<p style="margin:0 0 8px 0;"><b>TahtaKalem</b>, Pardus ve Linux kullanan etkileşimli tahtalar ile masaüstü sistemler için geliştirilmiş, tamamen ücretsiz ve açık kaynaklı bir ekran çizim uygulamasıdır.</p>'
            '<p style="margin:0 0 8px 0;">Uygulamanın tüm kaynak kodu, ikonları, arka plan sayfaları ve eğitim görselleri sıfırdan özgün olarak üretilmiştir ve <b>MIT Lisansı</b> altında dağıtılmaktadır.</p>'
            '<p style="margin:0 0 8px 0;">Bağımsız bir topluluk projesidir; kullanım ve dağıtımdan doğabilecek tüm sorumluluk kullanıcıya aittir.</p>'
            f'<p style="margin:0; color:#64748B; font-size:9.5px;">{BUILD_ID} • PyQt6 / X11-Wayland</p>'
        )
        self._lbl_about_text.setTextFormat(Qt.TextFormat.RichText)
        self._lbl_about_text.setWordWrap(True)
        self._lbl_about_text.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self._lbl_about_text.setStyleSheet("color: #334155; font-size: 10.5px; background: transparent; padding-right: 4px;")
        scroll.setWidget(self._lbl_about_text)

        btn_web = self._action_btn(page, "GitHub Sayfası", 80, 214)
        btn_web.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(WEB_LINK_URL)))
        self._stack.addWidget(page)

    # --- State sync & Navigation ---

    def show_centered(self, work_area: QRect) -> None:
        self._work_area = work_area
        x = work_area.left() + round((work_area.width() - self.width()) / 2.0)
        y = work_area.top() + round((work_area.height() - self.height()) / 2.0)
        self.move(x, y)
        self.refresh_ui()
        self.select_page(0, animate=False)
        self.show()
        self.raise_()

        self._clear_tab_effect()
        if self._btn_flash_target is not None:
            self._btn_flash_target.setGraphicsEffect(None)
            self._btn_flash_target = None
        fx = QGraphicsOpacityEffect(self._container)
        self._container.setGraphicsEffect(fx)
        anim = QPropertyAnimation(fx, b"opacity", self)
        anim.setDuration(300)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.finished.connect(lambda: self._container.setGraphicsEffect(None))
        self._open_anim = anim
        anim.start()

    def hideEvent(self, ev) -> None:  # type: ignore[override]
        self._speed_preview.stop_demo()
        super().hideEvent(ev)

    def refresh_ui(self, animate_pos: bool = False) -> None:
        s = self.settings
        pstyle = PenStyle(s.pen_style) if s.pen_style in (0, 1, 2) else PenStyle.STYLOGRAPH
        self._lbl_pen_type.setText(PEN_STYLE_NAMES[pstyle])
        self._lbl_ink_size.setText(f"Boyut : {s.ink_size}")
        self._color_dot.set_argb(s.ink_color)

        self._screen_preview.set_menu_preview(
            s.is_startup_position_default,
            s.left,
            s.top,
            self._work_area.width(),
            self._work_area.height(),
            animate=animate_pos,
        )

        self._chk_gesture.setChecked(s.is_gesture_enabled)
        self._chk_short_gesture.setChecked(s.is_short_gesture_enabled)
        self._chk_short_gesture.setEnabled(s.is_gesture_enabled)
        self._chk_side_arrows.setChecked(s.is_side_arrows_enabled)
        self._chk_bottom_dock.setChecked(s.show_bottom_dock)
        self._chk_close_confirm.setChecked(s.is_close_confirmation_enabled)

        self._chk_autostart.setChecked(s.auto_start)
        self._chk_preload.setChecked(s.pre_load and not s.auto_start)
        self._chk_preload.setEnabled(not s.auto_start)
        self._chk_autosave.setChecked(s.autosave_enabled)
        self._chk_smart_shape.setChecked(s.smart_shape_enabled)
        self._btn_lang.setText("Dil: Türkçe (TR)" if s.language == "tr" else "Language: English (EN)")

    def select_page(self, idx: int, animate: bool = True) -> None:
        self._stack.setCurrentIndex(idx)
        for i, btn in enumerate(self._nav_buttons):
            bold = bool(btn.property("bold_item"))
            pad = int(btn.property("pad_left"))
            weight = "bold" if bold else "normal"
            if i == idx:
                btn.setStyleSheet(
                    f"QPushButton {{ text-align: left; padding-left: {pad}px; border: none; "
                    f"color: {ACCENT_HEX}; background-color: #F0FDFA; font-weight: {weight}; font-size: 11px; }}"
                )
            else:
                btn.setStyleSheet(
                    f"QPushButton {{ text-align: left; padding-left: {pad}px; border: none; "
                    f"color: #334155; background-color: #FFFFFF; font-weight: {weight}; font-size: 11px; }}"
                )

        if idx == 4:
            self._speed_preview.start_demo()
        else:
            self._speed_preview.stop_demo()

        self.refresh_ui()
        if animate and self.isVisible():
            if self._open_anim is not None:
                self._open_anim.stop()
                self._container.setGraphicsEffect(None)
            self._clear_tab_effect()
            fx = QGraphicsOpacityEffect(self._stack)
            self._stack.setGraphicsEffect(fx)
            self._tab_fx = fx
            anim = QPropertyAnimation(fx, b"opacity", self)
            anim.setDuration(400)
            anim.setStartValue(0.0)
            anim.setEndValue(1.0)
            anim.finished.connect(self._clear_tab_effect)
            self._tab_anim = anim
            anim.start()

    def _on_save_pen(self) -> None:
        self.save_current_pen_requested.emit()
        self.refresh_ui()
        self._flash_button(self._btn_save_pen)

    def _on_reset_pen(self) -> None:
        self.reset_default_pen_requested.emit()
        self.refresh_ui()
        self._flash_button(self._btn_def_pen)

    def _on_save_pos(self) -> None:
        self.save_current_position_requested.emit()
        self.refresh_ui(animate_pos=True)
        self._flash_button(self._btn_save_pos)

    def _on_reset_pos(self) -> None:
        self.reset_default_position_requested.emit()
        self.refresh_ui(animate_pos=True)
        self._flash_button(self._btn_def_pos)

    def _on_save_favs(self) -> None:
        self.save_favourites_requested.emit()
        self._flash_button(self._btn_save_fav)

    def _on_reset_favs(self) -> None:
        self.reset_default_favourites_requested.emit()
        self._flash_button(self._btn_def_fav)

    def _on_speed_access_changed(self) -> None:
        self.settings.is_gesture_enabled = self._chk_gesture.isChecked()
        self.settings.is_short_gesture_enabled = self._chk_short_gesture.isChecked()
        self.settings.is_side_arrows_enabled = self._chk_side_arrows.isChecked()
        self.settings.show_bottom_dock = self._chk_bottom_dock.isChecked()
        self.settings.save()
        self.refresh_ui()
        self.settings_changed.emit()

    def _on_v2_opts_changed(self) -> None:
        self.settings.autosave_enabled = self._chk_autosave.isChecked()
        self.settings.smart_shape_enabled = self._chk_smart_shape.isChecked()
        self.settings.save()
        self.refresh_ui()
        self.settings_changed.emit()

    def _on_toggle_language(self) -> None:
        self.settings.language = "en" if self.settings.language == "tr" else "tr"
        self.settings.save()
        self.refresh_ui()
        self.settings_changed.emit()

    def _on_close_confirm_changed(self) -> None:
        self.settings.is_close_confirmation_enabled = self._chk_close_confirm.isChecked()
        self.settings.save()
        self.settings_changed.emit()

    def _on_autostart_changed(self) -> None:
        checked = self._chk_autostart.isChecked()
        self.settings.auto_start = checked
        if checked:
            self.settings.pre_load = False
        self.settings.save()
        self.settings.apply_autostart()
        self.refresh_ui()
        self.settings_changed.emit()

    def _on_preload_changed(self) -> None:
        if self.settings.auto_start:
            return
        self.settings.pre_load = self._chk_preload.isChecked()
        self.settings.save()
        self.settings.apply_autostart()
        self.refresh_ui()
        self.settings_changed.emit()

    def paintEvent(self, ev) -> None:  # type: ignore[override]
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        for pad, alpha in ((6, 18), (4, 30), (2, 48)):
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(0, 0, 0, alpha))
            p.drawRoundedRect(4 - pad // 2, 4 - pad // 2, 458 + pad, 284 + pad, 7, 7)
        p.end()

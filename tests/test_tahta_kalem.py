"""Comprehensive end-to-end test suite for TahtaKalem (MIT open-source Linux whiteboard)."""

from __future__ import annotations

import io
import math
import tarfile
from pathlib import Path

import pytest
from PyQt6.QtCore import QRect, Qt
from PyQt6.QtGui import QImage
from PyQt6.QtWidgets import QApplication

from tahta_kalem.app import TahtaKalemApp, main as app_main
from tahta_kalem.constants import (
    COLOR_SELECTOR_COLS,
    COLOR_SELECTOR_GRID,
    COLOR_SELECTOR_ROWS,
    ERASER_SIZES,
    FAV_ICON_FILES,
    GESTURE_ERASER_SIZE,
    INK_DIMENSIONS,
    INK_TO_SHAPE_SIZE,
    PEN_ICON_FILES,
    PRESET_COLORS,
    TOOLBAR_EXPANDED_BASE_HEIGHT,
    TOOLBAR_ICON_SIZE,
    TOOLBAR_MINIMIZED_HEIGHT,
    DrawState,
    PenStyle,
)
from tahta_kalem.models import (
    CanvasDocument,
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
from tahta_kalem.settings import (
    AppSettings,
    get_backgrounds_dir,
    get_library_dir,
    get_ui_asset,
)


@pytest.fixture
def tk_app(qtbot, tmp_path):
    settings = AppSettings()
    qt_app = QApplication.instance()
    assert qt_app is not None
    controller = TahtaKalemApp(
        qt_app=qt_app,
        settings=settings,
        work_area=QRect(0, 0, 1366, 768),
        show_splash=False,
    )
    controller.show()
    yield controller
    controller.collapse_submenus()
    controller.settings_win.hide()
    controller.arrow_left.hide()
    controller.arrow_right.hide()
    controller.toolbar.hide()
    controller.canvas.hide()


def test_all_original_ui_and_content_assets_present():
    for style_map in PEN_ICON_FILES.values():
        for fname in style_map.values():
            assert get_ui_asset(fname).exists(), f"Missing pen icon: {fname}"
    for tag, fname in FAV_ICON_FILES.items():
        assert get_ui_asset(fname).exists(), f"Missing fav icon for {tag}: {fname}"
    for extra in (
        "titlebar.png", "hand.png", "pen.png", "eraser.png", "shapes.png",
        "settings.png", "close.png", "tick.png", "colorselector.png",
        "resizeicon.png", "rotateicon.png", "sidearrowleft.png", "sidearrowright.png",
        "tahtakalem_logo_wide.png", "minimainmenu.png", "splashscreen1.png", "tahta-kalem.png",
        "tahta-kalem-16.png", "tahta-kalem-24.png", "tahta-kalem-32.png",
        "tahta-kalem-48.png", "tahta-kalem-64.png", "tahta-kalem-128.png", "tahta-kalem-256.png",
        "favgrayedundo.png", "favgrayedredo.png", "grayedundo.png", "grayedredo.png",
    ):
        assert get_ui_asset(extra).exists(), f"Missing UI asset: {extra}"

    bg_files = list(get_backgrounds_dir().rglob("*.png"))
    lib_files = list(get_library_dir().rglob("*.png"))
    assert len(bg_files) >= 24
    assert len(lib_files) >= 35


def test_zero_third_party_branding_in_source():
    project_root = Path(__file__).resolve().parent.parent
    forbidden = ("fatih kalem", "fatih_kalem", "fatih-kalem", "hasan yunus", "yegitek", "yeğitek", "fatihprojesi", "fpen_icon")
    for pattern in ("*.py", "*.md", "*.toml", "*.desktop", "*.sh"):
        for fpath in project_root.rglob(pattern):
            if fpath.name == "test_tahta_kalem.py" or ".pytest_cache" in fpath.parts:
                continue
            lower = fpath.read_text(encoding="utf-8", errors="ignore").lower()
            for token in forbidden:
                assert token not in lower, f"Found forbidden token '{token}' in {fpath}"


def test_minimize_expand_and_nopen_clickthrough(tk_app):
    assert tk_app.is_minimized is True
    assert tk_app.canvas._click_through is True
    assert tk_app.toolbar.border_height == TOOLBAR_MINIMIZED_HEIGHT

    tk_app.toggle_minimize()
    assert tk_app.is_minimized is False
    assert tk_app.canvas._click_through is False
    assert tk_app.canvas._show_frame is True
    assert tk_app.toolbar.border_height == TOOLBAR_EXPANDED_BASE_HEIGHT

    tk_app.activate_nopen(int(PenStyle.MARKER))
    assert tk_app.is_nopen is True
    assert tk_app.draw_state == DrawState.NO_PEN
    assert tk_app.canvas._click_through is True

    tk_app.on_pen_color_selected(int(PenStyle.STYLOGRAPH), 1)
    assert tk_app.is_nopen is False
    assert tk_app.draw_state == DrawState.PEN
    assert tk_app.canvas._click_through is False
    assert tk_app.ink_color == PRESET_COLORS[PenStyle.STYLOGRAPH][1]

    tk_app.doc.add_stroke(make_line_stroke((10, 10), (100, 100), tk_app.ink_color, 3))
    assert len(tk_app.doc.strokes) == 1
    tk_app.toggle_minimize()
    assert tk_app.is_minimized is True
    assert tk_app.canvas._click_through is True
    assert len(tk_app.doc.strokes) == 0


def test_pen_submenu_tabs_colors_sizes_and_24_cartela(tk_app):
    tk_app.expand()
    tk_app.on_pen_button_clicked()
    assert tk_app.submenu.isVisible()
    assert tk_app.submenu.kind == "pen"

    tk_app.submenu.handle_left_click(40, 20)
    assert tk_app.pen_style == PenStyle.MARKER

    tk_app.submenu.handle_left_click(100, 50)
    assert tk_app.color_no == 3
    assert tk_app.ink_color == PRESET_COLORS[PenStyle.MARKER][3]
    assert not tk_app.submenu.isVisible()

    for sz, x_hit in [(1, 22), (2, 40), (3, 60), (4, 82), (5, 105), (6, 135)]:
        tk_app.on_pen_button_clicked()
        tk_app.submenu.handle_left_click(x_hit, 120)
        assert tk_app.ink_size == sz
        assert tk_app.canvas.shape_size == INK_TO_SHAPE_SIZE[sz]
        assert (tk_app.canvas.ink_width, tk_app.canvas.ink_height) == INK_DIMENSIONS[tk_app.pen_style][sz]

    for r_idx, (ylo, yhi) in enumerate(COLOR_SELECTOR_ROWS):
        for c_idx, (xlo, xhi) in enumerate(COLOR_SELECTOR_COLS):
            tk_app.show_color_selector()
            assert tk_app.submenu.kind == "color_selector"
            tk_app.submenu.handle_left_click((xlo + xhi) / 2.0, (ylo + yhi) / 2.0)
            r, g, b = COLOR_SELECTOR_GRID[r_idx][c_idx]
            assert tk_app.color_no == 7
            assert tk_app.ink_color == (255, r, g, b)


def test_all_6_shape_generators():
    color = (255, 255, 0, 0)
    line = make_line_stroke((10, 20), (110, 220), color, 3)
    assert line.points == [(10, 20), (110, 220)]
    dashes = make_dash_line_strokes((0, 0), (200, 0), color, 3)
    assert len(dashes) == 7
    arrow = make_arrow_stroke((10, 100), (210, 100), color, 3)
    assert len(arrow.points) == 6
    rect = make_rectangle_stroke((10, 20), (110, 80), color, 5)
    assert len(rect.points) == 5 and rect.points[0] == rect.points[-1]
    ell = make_ellipse_stroke((200, 200), (300, 250), color, 3)
    assert len(ell.points) == 65
    t1 = make_triangle_step1_stroke((0, 0), (100, 0), color, 3)
    t2 = make_triangle_step2_stroke((0, 0), (100, 0), (50, 80), color, 3)
    assert len(t1.points) == 2 and len(t2.points) == 6


def test_triangle_two_step_and_cancel(tk_app):
    tk_app.expand()
    tk_app.activate_shape(int(DrawState.TRIANGLE))
    c = tk_app.canvas
    c._p_start = (100.0, 100.0)
    c._is_drawing = True
    c._update_shape_preview((250.0, 100.0))
    assert len(tk_app.doc.strokes) == 1
    c._triangle_step2 = True
    c._is_drawing = False
    c.cancel_triangle()
    assert c._triangle_step2 is False and len(tk_app.doc.strokes) == 0

    c._p_start = (100.0, 100.0)
    c._is_drawing = True
    c._update_shape_preview((250.0, 100.0))
    c._triangle_step2 = True
    c._update_shape_preview((175.0, 220.0))
    assert len(tk_app.doc.strokes) == 1 and len(tk_app.doc.strokes[0].points) == 6


def test_rotated_eraser_splits_stroke_and_batches_undo():
    doc = CanvasDocument()
    doc.add_stroke(make_line_stroke((0.0, 100.0), (300.0, 100.0), (255, 0, 0, 0), 5))
    assert doc.erase_at(150.0, 100.0, 20.0, 32.0) is True
    assert len(doc.strokes) == 2 and doc.frame_no == 2
    assert doc.erase_at(170.0, 100.0, 20.0, 32.0) is True
    assert doc.frame_no == 2
    doc.end_erase_drag()
    assert doc.undo() is True and len(doc.strokes) == 1
    assert doc.redo() is True and len(doc.strokes) == 2


def test_curtain_background_library_and_unified_clear_undo(tk_app):
    tk_app.expand()
    bg_path = str(next(get_backgrounds_dir().rglob("*.png")))
    lib_path = str(next(get_library_dir().rglob("*.png")))

    tk_app.doc.add_stroke(make_line_stroke((20, 20), (200, 200), (255, 255, 0, 0), 3))
    assert tk_app.activate_background_paper(bg_path) is True
    assert tk_app.activate_library(lib_path) is True
    al = tk_app.canvas.active_lib
    al.margin_left = 300.0
    al.margin_top = 150.0
    al.scale_ratio = 1.5
    al.last_scale_ratio = 1.5
    al.rotation_angle = 30.0
    tk_app.canvas.commit_active_library()
    assert len(tk_app.doc.library_items) == 1

    placed = tk_app.doc.library_items[0]
    assert tk_app.canvas.reselect_library_at(placed.x + placed.width / 2.0, placed.y + placed.height / 2.0) is True
    tk_app.canvas.active_lib.margin_left += 40.0
    tk_app.canvas.commit_active_library()
    assert len(tk_app.doc.library_items) == 2

    tk_app.toggle_curtain()
    tk_app.doc.update_curtain_rect((100.0, 100.0), (500.0, 400.0))
    tk_app.doc.place_curtain()
    tk_app._on_curtain_placed()
    assert tk_app.doc.curtain_visible is True

    tk_app.clear_canvas()
    assert len(tk_app.doc.strokes) == 0
    assert tk_app.doc.backgrounds_visible is False
    assert tk_app.doc.library_visible is False
    assert tk_app.doc.curtain_visible is False

    tk_app.undo()
    assert len(tk_app.doc.strokes) == 1
    assert tk_app.doc.backgrounds_visible is True
    assert tk_app.doc.library_visible is True
    assert tk_app.doc.curtain_visible is True


def test_all_46_favourites_add_execute_remove(tk_app):
    tk_app.expand()
    tk_app.on_pen_button_clicked()
    tk_app.submenu.handle_left_click(40, 20)
    tk_app.submenu.handle_right_click(35, 50)
    tk_app.submenu.handle_right_click(105, 120)
    assert tk_app.favourites == ["MarkerRed", "Size5"]
    assert tk_app.add_favourite("MarkerRed") is False
    assert tk_app.toolbar.border_height == TOOLBAR_EXPANDED_BASE_HEIGHT + 2 * TOOLBAR_ICON_SIZE

    for tag in [t for t in FAV_ICON_FILES if t not in ("Library", "Background")]:
        tk_app.execute_favourite(tag)
    assert tk_app.remove_favourite(0) is True


def test_gestures_and_side_arrows(tk_app):
    tk_app.expand()
    tk_app.on_pen_color_selected(int(PenStyle.STYLOGRAPH), 3)
    tk_app.canvas.gesture_down((500.0, 400.0))
    tk_app.canvas.gesture_move((350.0, 405.0))
    tk_app.canvas.gesture_up()
    assert tk_app.color_no == 1

    tk_app.canvas.gesture_down((500.0, 400.0))
    tk_app.canvas.gesture_move((500.0, 560.0))
    tk_app.canvas.gesture_up()
    assert tk_app.draw_state == DrawState.ERASER
    assert (tk_app.canvas.eraser_w, tk_app.canvas.eraser_h) == GESTURE_ERASER_SIZE

    tk_app._on_side_arrow_clicked("left")
    assert tk_app.toolbar._phys_timer.isActive() is True
    tk_app.toolbar.stop_physics()


def test_settings_persistence_and_xdg_autostart(tmp_path):
    s_path = tmp_path / "settings.json"
    d_path = tmp_path / "autostart" / "tahta-kalem.desktop"
    s = AppSettings(pen_style=int(PenStyle.MARKER), ink_size=5, auto_start=True, favourites=["Undo", "Redo"])
    s.save(s_path)
    s.apply_autostart(d_path)
    assert d_path.exists()
    loaded = AppSettings.load(s_path)
    assert loaded.pen_style == int(PenStyle.MARKER) and loaded.ink_size == 5
    s.auto_start = False
    s.apply_autostart(d_path)
    assert not d_path.exists()


def test_preload_cli_exits_cleanly():
    assert app_main(["/PreLoad"]) == 0
    assert app_main(["--preload"]) == 0


def test_fit_stroke_to_curve_and_dynamic_ink_nib_cursors(tk_app):
    raw = [(float(i * 10), 100.0 + (3.5 if i % 2 else -3.5) + 25.0 * (i / 20.0)) for i in range(21)]
    smoothed = fit_stroke_to_curve(raw)
    assert smoothed[0] == raw[0] and smoothed[-1] == raw[-1]

    def _curvature_sum(pts):
        total = 0.0
        for i in range(1, len(pts) - 1):
            ax, ay = pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]
            bx, by = pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]
            na, nb = math.hypot(ax, ay), math.hypot(bx, by)
            if na > 1e-6 and nb > 1e-6:
                total += math.acos(max(-1.0, min(1.0, (ax * bx + ay * by) / (na * nb))))
        return total

    assert _curvature_sum(smoothed) < _curvature_sum(raw) * 0.5

    tk_app.expand()
    tk_app.on_pen_color_selected(int(PenStyle.MARKER), 1)
    tk_app.on_pen_size_selected(5)
    cur_m = tk_app.canvas.cursor()
    assert cur_m.shape() == Qt.CursorShape.BitmapCursor
    pm_m = cur_m.pixmap()
    col_m = pm_m.toImage().pixelColor(pm_m.width() // 2, pm_m.height() // 2)
    assert col_m.red() > 200 and col_m.blue() < 50

    tk_app.on_pen_color_selected(int(PenStyle.STYLOGRAPH), 2)
    pm_s = tk_app.canvas.cursor().pixmap()
    col_s = pm_s.toImage().pixelColor(pm_s.width() // 2, pm_s.height() // 2)
    assert col_s.blue() > 120

    tk_app.on_pen_color_selected(int(PenStyle.HIGHLIGHTER), 4)
    pm_h = tk_app.canvas.cursor().pixmap()
    col_h = pm_h.toImage().pixelColor(pm_h.width() // 2, pm_h.height() // 2)
    assert 90 <= col_h.alpha() <= 180

    tk_app.activate_eraser_preset(2)
    assert tk_app.canvas.cursor().shape() == Qt.CursorShape.BlankCursor


def test_settings_window_branding_checkboxes_and_animations(tk_app):
    tk_app.expand()
    tk_app.on_settings_clicked()
    sw = tk_app.settings_win
    if sw._open_anim is not None:
        sw._open_anim.stop()
    sw._container.setGraphicsEffect(None)

    assert "TahtaKalem" in sw._lbl_brand.text()
    about = sw._lbl_about_text.text()
    assert "TahtaKalem" in about and "MIT" in about and "Build " in about

    sw.select_page(4, animate=True)
    assert sw._speed_preview._timer.isActive() is True
    cb = sw._chk_side_arrows
    cb.setChecked(False)
    img = QImage(cb.size(), QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.white)
    cb.render(img)
    non_white = sum(
        1 for x in range(16) for y in range(min(20, img.height()))
        if (c := img.pixelColor(x, y)) and (c.red() < 200 or c.green() < 200 or c.blue() < 200)
    )
    assert non_white >= 30


def test_deb_package_builder(tmp_path):
    import importlib.util

    project_root = Path(__file__).resolve().parent.parent
    spec = importlib.util.spec_from_file_location("build_deb", project_root / "packaging" / "build_deb.py")
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)

    out_deb = tmp_path / "tahta-kalem_test.deb"
    built = mod.build_deb(project_root, out_deb)
    raw = built.read_bytes()
    assert raw.startswith(b"!<arch>\n")

    pos = 8
    members = {}
    while pos < len(raw):
        hdr = raw[pos : pos + 60]
        name = hdr[:16].decode("ascii").strip()
        size = int(hdr[48:58].decode("ascii").strip())
        members[name] = raw[pos + 60 : pos + 60 + size]
        pos += 60 + size + (size % 2)

    with tarfile.open(fileobj=io.BytesIO(members["data.tar.gz"]), mode="r:gz") as dtf:
        dnames = set(dtf.getnames())
        assert "./usr/bin/tahta-kalem" in dnames
        assert "./usr/share/applications/tahta-kalem.desktop" in dnames
        for sz in (16, 24, 32, 48, 64, 128, 256):
            assert f"./usr/share/icons/hicolor/{sz}x{sz}/apps/tahta-kalem.png" in dnames
        assert "./usr/share/pixmaps/tahta-kalem.png" in dnames
        assert "./usr/lib/tahta-kalem/tahta_kalem/app.py" in dnames

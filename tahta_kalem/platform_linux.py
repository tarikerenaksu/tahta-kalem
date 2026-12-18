"""Linux platform integration:
- Zero-flicker X11 ShapeInput click-through via libX11 + libXfixes (with Qt fallback for Wayland/Windows)
- Always-on-top / overlay window flags helper for X11 & Wayland compositors
- Single-instance application lock via QLocalServer
"""

from __future__ import annotations

import ctypes
import ctypes.util
import os
import sys
from typing import Optional

from PyQt6.QtCore import Qt
from PyQt6.QtNetwork import QLocalServer, QLocalSocket
from PyQt6.QtWidgets import QWidget

# X11 ShapeInput constant
_X11_SHAPE_INPUT = 2


class _X11Helper:
    """Lazy-loaded libX11 + libXfixes bridge for flicker-free input-shape toggling on Linux X11."""

    def __init__(self) -> None:
        self._available = False
        self._x11 = None
        self._xfixes = None
        self._display = None
        if not sys.platform.startswith("linux"):
            return
        # Only attempt X11 native calls when running on xcb platform plugin
        if os.environ.get("QT_QPA_PLATFORM", "").startswith("wayland"):
            return
        if not os.environ.get("DISPLAY"):
            return
        try:
            x11_name = ctypes.util.find_library("X11") or "libX11.so.6"
            xfixes_name = ctypes.util.find_library("Xfixes") or "libXfixes.so.3"
            self._x11 = ctypes.CDLL(x11_name)
            self._xfixes = ctypes.CDLL(xfixes_name)

            self._x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
            self._x11.XOpenDisplay.restype = ctypes.c_void_p
            self._x11.XFlush.argtypes = [ctypes.c_void_p]
            self._x11.XFlush.restype = ctypes.c_int

            self._xfixes.XFixesCreateRegion.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int]
            self._xfixes.XFixesCreateRegion.restype = ctypes.c_ulong
            self._xfixes.XFixesDestroyRegion.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
            self._xfixes.XFixesDestroyRegion.restype = None
            self._xfixes.XFixesSetWindowShapeRegion.argtypes = [
                ctypes.c_void_p,
                ctypes.c_ulong,
                ctypes.c_int,
                ctypes.c_int,
                ctypes.c_int,
                ctypes.c_ulong,
            ]
            self._xfixes.XFixesSetWindowShapeRegion.restype = None

            self._display = self._x11.XOpenDisplay(None)
            if self._display:
                self._available = True
        except Exception:
            self._available = False

    @property
    def available(self) -> bool:
        return self._available

    def set_click_through(self, win_id: int, enabled: bool) -> bool:
        if not self._available or not self._display or not win_id:
            return False
        try:
            if enabled:
                # Empty XFixes region => all pointer/touch events pass through to windows below
                region = self._xfixes.XFixesCreateRegion(self._display, None, 0)
                self._xfixes.XFixesSetWindowShapeRegion(
                    self._display, ctypes.c_ulong(win_id), _X11_SHAPE_INPUT, 0, 0, region
                )
                self._xfixes.XFixesDestroyRegion(self._display, region)
            else:
                # Region = 0 (None) restores the full default bounding input shape
                self._xfixes.XFixesSetWindowShapeRegion(
                    self._display, ctypes.c_ulong(win_id), _X11_SHAPE_INPUT, 0, 0, ctypes.c_ulong(0)
                )
            self._x11.XFlush(self._display)
            return True
        except Exception:
            return False


_x11_helper: Optional[_X11Helper] = None


def _get_x11_helper() -> _X11Helper:
    global _x11_helper
    if _x11_helper is None:
        _x11_helper = _X11Helper()
    return _x11_helper


def set_window_click_through(widget: QWidget, click_through: bool) -> None:
    """Enable or disable mouse/touch click-through on an overlay window.

    Uses zero-flicker XFixes ShapeInput on Linux X11, and cleanly falls back
    to Qt's WindowTransparentForInput flag on Wayland / Windows / macOS.
    """
    was_visible = widget.isVisible()
    helper = _get_x11_helper()
    if helper.available and was_visible:
        try:
            win_id = int(widget.winId())
            if helper.set_click_through(win_id, click_through):
                widget.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, click_through)
                return
        except Exception:
            pass

    # Cross-platform / Wayland / Windows fallback
    current = bool(widget.windowFlags() & Qt.WindowType.WindowTransparentForInput)
    widget.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, click_through)
    if current != click_through:
        widget.setWindowFlag(Qt.WindowType.WindowTransparentForInput, click_through)
        if was_visible:
            widget.show()


def overlay_window_flags(is_tool: bool = False) -> Qt.WindowType:
    """Return frameless always-on-top overlay flags suitable for Linux X11/XWayland & Wayland.

    Auxiliary chrome windows (toolbar, submenus, side arrows, settings) use
    X11BypassWindowManagerHint on Linux X11/XWayland so they never clutter the
    taskbar with duplicate icons, stay strictly on top, and support exact move().
    """
    flags = (
        Qt.WindowType.FramelessWindowHint
        | Qt.WindowType.WindowStaysOnTopHint
    )
    if is_tool:
        flags |= Qt.WindowType.Tool
        if sys.platform.startswith("linux") and not os.environ.get("QT_QPA_PLATFORM", "").startswith("wayland"):
            flags |= Qt.WindowType.X11BypassWindowManagerHint
    return flags


class SingleInstanceGuard:
    """Prevents multiple simultaneous TahtaKalem instances (prevents duplicate instances).

    When a second instance is launched while the first is already running, it sends
    an ACTIVATE message over the local socket so the running instance surfaces/expands
    instead of silently doing nothing.
    """

    def __init__(self, app_id: str = "tahta-kalem-single-instance") -> None:
        self._app_id = app_id
        self._server: Optional[QLocalServer] = None
        self._on_activate = None

    def set_activation_callback(self, callback) -> None:
        self._on_activate = callback

    def acquire(self) -> bool:
        """Return True if this process is the primary instance, False if another is already running."""
        probe = QLocalSocket()
        probe.connectToServer(self._app_id)
        if probe.waitForConnected(200):
            probe.write(b"ACTIVATE\n")
            probe.flush()
            probe.waitForBytesWritten(200)
            probe.disconnectFromServer()
            return False

        # Clean up stale socket after a crash
        QLocalServer.removeServer(self._app_id)
        server = QLocalServer()
        if not server.listen(self._app_id):
            return False
        server.newConnection.connect(self._handle_connection)
        self._server = server
        return True

    def _handle_connection(self) -> None:
        if self._server is None:
            return
        while self._server.hasPendingConnections():
            sock = self._server.nextPendingConnection()
            if sock is not None:
                sock.waitForReadyRead(100)
                sock.readAll()
                sock.disconnectFromServer()
                sock.deleteLater()
        if self._on_activate is not None:
            self._on_activate()

    def release(self) -> None:
        if self._server is not None:
            try:
                self._server.close()
            except Exception:
                pass
            self._server = None
        QLocalServer.removeServer(self._app_id)

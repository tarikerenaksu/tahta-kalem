"""Settings persistence (XDG config), Linux XDG autostart management,
and bundled asset path resolution for TahtaKalem.
"""

from __future__ import annotations

import json
import os
import shutil
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import List, Optional, Tuple

from .constants import (
    DEFAULT_COLOR_NO,
    DEFAULT_INK_COLOR,
    DEFAULT_INK_SIZE,
    DEFAULT_PEN_STYLE,
    MAX_FAVOURITES,
    PenStyle,
)


def get_assets_root() -> Path:
    """Resolve the bundled assets directory (ui, Arka Plan Sayfaları, Görseller)."""
    pkg_assets = Path(__file__).resolve().parent / "assets"
    if pkg_assets.exists():
        return pkg_assets
    # System-wide Linux install fallback
    sys_assets = Path("/usr/share/tahta-kalem/assets")
    if sys_assets.exists():
        return sys_assets
    return pkg_assets


def get_ui_asset(filename: str) -> Path:
    """Return path to a UI PNG/ICO asset (case-insensitive lookup for safety)."""
    ui_dir = get_assets_root() / "ui"
    direct = ui_dir / filename.lower()
    if direct.exists():
        return direct
    exact = ui_dir / filename
    if exact.exists():
        return exact
    # Fallback case-insensitive scan
    target = filename.lower()
    if ui_dir.exists():
        for entry in ui_dir.iterdir():
            if entry.name.lower() == target:
                return entry
    return direct


def get_backgrounds_dir() -> Path:
    return get_assets_root() / "Arka Plan Sayfaları"


def get_library_dir() -> Path:
    return get_assets_root() / "Görseller"


def get_config_dir() -> Path:
    xdg = os.environ.get("XDG_CONFIG_HOME")
    if xdg:
        return Path(xdg) / "tahta-kalem"
    return Path.home() / ".config" / "tahta-kalem"


def get_settings_path() -> Path:
    return get_config_dir() / "settings.json"


def get_autostart_desktop_path() -> Path:
    xdg = os.environ.get("XDG_CONFIG_HOME")
    base = Path(xdg) if xdg else (Path.home() / ".config")
    return base / "autostart" / "tahta-kalem.desktop"


def _resolve_exec_command() -> str:
    """Determine best command to launch TahtaKalem from XDG autostart."""
    installed = shutil.which("tahta-kalem")
    if installed:
        return installed
    if getattr(sys, "frozen", False):
        return sys.executable
    return f"{sys.executable} -m tahta_kalem"


@dataclass
class AppSettings:
    """Application settings with Linux XDG JSON persistence."""

    pen_style: int = int(DEFAULT_PEN_STYLE)
    color_no: int = DEFAULT_COLOR_NO
    ink_size: int = DEFAULT_INK_SIZE
    ink_color: Tuple[int, int, int, int] = DEFAULT_INK_COLOR  # (A, R, G, B)
    is_startup_position_default: bool = True
    left: int = 0
    top: int = 0
    auto_start: bool = False
    pre_load: bool = False
    is_side_arrows_enabled: bool = True
    is_short_gesture_enabled: bool = True
    is_close_confirmation_enabled: bool = False
    is_gesture_enabled: bool = True
    smart_shape_enabled: bool = False
    autosave_enabled: bool = True
    show_bottom_dock: bool = True
    language: str = "tr"
    favourites: List[str] = field(default_factory=list)

    @classmethod
    def load(cls, path: Optional[Path] = None) -> "AppSettings":
        target = path or get_settings_path()
        if not target.exists():
            s = cls()
            s.sync_from_autostart_file()
            return s
        try:
            data = json.loads(target.read_text(encoding="utf-8"))
            color_raw = data.get("ink_color", list(DEFAULT_INK_COLOR))
            if isinstance(color_raw, (list, tuple)) and len(color_raw) == 4:
                ink_color = tuple(int(c) for c in color_raw)
            else:
                ink_color = DEFAULT_INK_COLOR
            favs = [str(f) for f in data.get("favourites", []) if f][:MAX_FAVOURITES]
            settings = cls(
                pen_style=int(data.get("pen_style", int(DEFAULT_PEN_STYLE))),
                color_no=int(data.get("color_no", DEFAULT_COLOR_NO)),
                ink_size=int(data.get("ink_size", DEFAULT_INK_SIZE)),
                ink_color=ink_color,  # type: ignore[arg-type]
                is_startup_position_default=bool(data.get("is_startup_position_default", True)),
                left=int(data.get("left", 0)),
                top=int(data.get("top", 0)),
                auto_start=bool(data.get("auto_start", False)),
                pre_load=bool(data.get("pre_load", False)),
                is_side_arrows_enabled=bool(data.get("is_side_arrows_enabled", True)),
                is_short_gesture_enabled=bool(data.get("is_short_gesture_enabled", True)),
                is_close_confirmation_enabled=bool(data.get("is_close_confirmation_enabled", False)),
                is_gesture_enabled=bool(data.get("is_gesture_enabled", True)),
                smart_shape_enabled=bool(data.get("smart_shape_enabled", False)),
                autosave_enabled=bool(data.get("autosave_enabled", True)),
                show_bottom_dock=bool(data.get("show_bottom_dock", True)),
                language=str(data.get("language", "tr")) if str(data.get("language", "tr")) in ("tr", "en") else "tr",
                favourites=favs,
            )
            return settings
        except Exception:
            return cls()

    def save(self, path: Optional[Path] = None) -> None:
        target = path or get_settings_path()
        target.parent.mkdir(parents=True, exist_ok=True)
        payload = asdict(self)
        payload["ink_color"] = list(self.ink_color)
        payload["favourites"] = list(self.favourites[:MAX_FAVOURITES])
        target.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    def reset_default_pen(self) -> None:
        self.pen_style = int(DEFAULT_PEN_STYLE)
        self.color_no = DEFAULT_COLOR_NO
        self.ink_size = DEFAULT_INK_SIZE
        self.ink_color = DEFAULT_INK_COLOR

    def reset_default_position(self) -> None:
        self.is_startup_position_default = True
        self.left = 0
        self.top = 0

    def reset_default_favourites(self) -> None:
        self.favourites = []

    def sync_from_autostart_file(self, desktop_path: Optional[Path] = None) -> None:
        """Inspect ~/.config/autostart/tahta-kalem.desktop to sync AutoStart/PreLoad flags."""
        p = desktop_path or get_autostart_desktop_path()
        if not p.exists():
            return
        try:
            content = p.read_text(encoding="utf-8")
            if "/PreLoad" in content or "--preload" in content:
                self.auto_start = False
                self.pre_load = True
            else:
                self.auto_start = True
                self.pre_load = False
        except Exception:
            pass

    def apply_autostart(self, desktop_path: Optional[Path] = None) -> None:
        """Write or remove native Linux XDG autostart .desktop file."""
        p = desktop_path or get_autostart_desktop_path()
        if not self.auto_start and not self.pre_load:
            if p.exists():
                try:
                    p.unlink()
                except OSError:
                    pass
            return

        p.parent.mkdir(parents=True, exist_ok=True)
        cmd = _resolve_exec_command()
        if self.pre_load and not self.auto_start:
            cmd = f"{cmd} --preload"
        icon_val = "tahta-kalem" if Path("/usr/share/pixmaps/tahta-kalem.png").exists() else str(get_ui_asset("tahta-kalem.png"))
        desktop_content = (
            "[Desktop Entry]\n"
            "Type=Application\n"
            "Name=TahtaKalem\n"
            "Comment=Açık Kaynak Etkileşimli Tahta Kalem Uygulaması\n"
            f"Exec={cmd}\n"
            f"Icon={icon_val}\n"
            "Terminal=false\n"
            "StartupWMClass=tahta-kalem\n"
            "X-GNOME-Autostart-enabled=true\n"
            "Categories=Education;Graphics;\n"
        )
        p.write_text(desktop_content, encoding="utf-8")

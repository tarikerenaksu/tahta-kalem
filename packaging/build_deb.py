"""Pure-Python Debian/Pardus .deb package builder for TahtaKalem.

Builds a valid `tahta-kalem_1.0.0_all.deb` (ar archive with debian-binary,
control.tar.gz, and data.tar.gz) on any OS without requiring `dpkg-deb`.
"""

from __future__ import annotations

import io
import os
import tarfile
import time
from pathlib import Path

VERSION = "2.0.0"
PKG_NAME = "tahta-kalem"


def _add_bytes_to_tar(tf: tarfile.TarFile, arcname: str, data: bytes, mode: int = 0o644) -> None:
    info = tarfile.TarInfo(name=arcname)
    info.size = len(data)
    info.mode = mode
    info.uid = 0
    info.gid = 0
    info.uname = "root"
    info.gname = "root"
    info.mtime = int(time.time())
    tf.addfile(info, io.BytesIO(data))


def _add_dir_to_tar(tf: tarfile.TarFile, arcname: str, mode: int = 0o755) -> None:
    info = tarfile.TarInfo(name=arcname)
    info.type = tarfile.DIRTYPE
    info.mode = mode
    info.uid = 0
    info.gid = 0
    info.uname = "root"
    info.gname = "root"
    info.mtime = int(time.time())
    tf.addfile(info)


def _ar_entry(name: str, payload: bytes) -> bytes:
    header = (
        f"{name:<16}"
        f"{int(time.time()):<12}"
        f"{'0':<6}"
        f"{'0':<6}"
        f"{'100644':<8}"
        f"{len(payload):<10}"
        "`\n"
    ).encode("ascii")
    assert len(header) == 60
    out = header + payload
    if len(payload) % 2 == 1:
        out += b"\n"
    return out


def build_deb(project_root: Path, output_path: Path) -> Path:
    pkg_dir = project_root / "tahta_kalem"
    desktop_src = project_root / "packaging" / "tahta-kalem.desktop"
    icon_src = pkg_dir / "assets" / "ui" / "tahta-kalem.png"

    data_buf = io.BytesIO()
    total_bytes = 0
    with tarfile.open(fileobj=data_buf, mode="w:gz", format=tarfile.GNU_FORMAT) as tf:
        created_dirs: set[str] = set()

        def ensure_dirs(arc_file: str) -> None:
            parts = arc_file.split("/")[:-1]
            cur = ""
            for p in parts:
                cur = f"{cur}/{p}" if cur else p
                if cur not in created_dirs:
                    _add_dir_to_tar(tf, f"./{cur}/")
                    created_dirs.add(cur)

        launcher = (
            "#!/usr/bin/env bash\n"
            'export PYTHONPATH="/usr/lib/tahta-kalem${PYTHONPATH:+:$PYTHONPATH}"\n'
            'if [ -n "${DISPLAY:-}" ] && [ -z "${QT_QPA_PLATFORM:-}" ]; then\n'
            '    export QT_QPA_PLATFORM=xcb\n'
            'fi\n'
            'exec python3 -m tahta_kalem "$@"\n'
        ).encode("utf-8")
        ensure_dirs("usr/bin/tahta-kalem")
        _add_bytes_to_tar(tf, "./usr/bin/tahta-kalem", launcher, mode=0o755)
        total_bytes += len(launcher)

        desktop_bytes = desktop_src.read_text(encoding="utf-8").replace("\r\n", "\n").encode("utf-8")
        ensure_dirs("usr/share/applications/tahta-kalem.desktop")
        _add_bytes_to_tar(tf, "./usr/share/applications/tahta-kalem.desktop", desktop_bytes, mode=0o644)
        total_bytes += len(desktop_bytes)

        # AppStream metainfo (Pardus Mağaza / GNOME Software / KDE Discover)
        meta_src = project_root / "packaging" / "io.github.tarikerenaksu.TahtaKalem.metainfo.xml"
        if meta_src.exists():
            meta_bytes = meta_src.read_text(encoding="utf-8").replace("\r\n", "\n").encode("utf-8")
            ensure_dirs("usr/share/metainfo/io.github.tarikerenaksu.TahtaKalem.metainfo.xml")
            _add_bytes_to_tar(tf, "./usr/share/metainfo/io.github.tarikerenaksu.TahtaKalem.metainfo.xml", meta_bytes, mode=0o644)
            total_bytes += len(meta_bytes)

        # MIME type registration for .tkalem lesson files
        mime_src = project_root / "packaging" / "tahta-kalem-mime.xml"
        if mime_src.exists():
            mime_bytes = mime_src.read_text(encoding="utf-8").replace("\r\n", "\n").encode("utf-8")
            ensure_dirs("usr/share/mime/packages/tahta-kalem.xml")
            _add_bytes_to_tar(tf, "./usr/share/mime/packages/tahta-kalem.xml", mime_bytes, mode=0o644)
            total_bytes += len(mime_bytes)

        ui_dir = pkg_dir / "assets" / "ui"
        for sz in (16, 24, 32, 48, 64, 128, 256):
            sized_src = ui_dir / f"tahta-kalem-{sz}.png"
            raw_icon = sized_src.read_bytes() if sized_src.exists() else icon_src.read_bytes()
            arc_icon = f"usr/share/icons/hicolor/{sz}x{sz}/apps/tahta-kalem.png"
            ensure_dirs(arc_icon)
            _add_bytes_to_tar(tf, f"./{arc_icon}", raw_icon, mode=0o644)
            total_bytes += len(raw_icon)

        pixmap_bytes = icon_src.read_bytes()
        ensure_dirs("usr/share/pixmaps/tahta-kalem.png")
        _add_bytes_to_tar(tf, "./usr/share/pixmaps/tahta-kalem.png", pixmap_bytes, mode=0o644)
        total_bytes += len(pixmap_bytes)

        for root, dirs, files in os.walk(pkg_dir):
            dirs[:] = sorted(d for d in dirs if d != "__pycache__")
            for fname in sorted(files):
                if fname.endswith((".pyc", ".pyo")):
                    continue
                fpath = Path(root) / fname
                rel = fpath.relative_to(project_root).as_posix()
                arc = f"usr/lib/tahta-kalem/{rel}"
                ensure_dirs(arc)
                raw = fpath.read_bytes()
                if fpath.suffix == ".py":
                    raw = raw.replace(b"\r\n", b"\n")
                _add_bytes_to_tar(tf, f"./{arc}", raw, mode=0o644)
                total_bytes += len(raw)

    data_tar_gz = data_buf.getvalue()

    installed_kb = max(1, total_bytes // 1024)
    control_text = (
        f"Package: {PKG_NAME}\n"
        f"Version: {VERSION}\n"
        "Section: education\n"
        "Priority: optional\n"
        "Architecture: all\n"
        "Depends: python3 (>= 3.9), python3-pyqt6, libxfixes3\n"
        f"Installed-Size: {installed_kb}\n"
        "Maintainer: TahtaKalem Contributors <tahta-kalem@local>\n"
        "Description: TahtaKalem Acik Kaynak Etkilesimli Tahta Kalem Uygulamasi\n"
        " Pardus ETAP, Debian, Ubuntu ve Raspberry Pi OS icin PyQt6 ile\n"
        " gelistirilmis, tamamen ozgun ve MIT lisansli ekran cizim uygulamasi.\n"
    ).encode("utf-8")

    postinst = (
        "#!/bin/sh\n"
        "set -e\n"
        "if command -v update-desktop-database >/dev/null 2>&1; then\n"
        "    update-desktop-database /usr/share/applications || true\n"
        "fi\n"
        "if command -v update-mime-database >/dev/null 2>&1; then\n"
        "    update-mime-database /usr/share/mime || true\n"
        "fi\n"
        "if command -v gtk-update-icon-cache >/dev/null 2>&1; then\n"
        "    gtk-update-icon-cache -f -t /usr/share/icons/hicolor || true\n"
        "fi\n"
        "exit 0\n"
    ).encode("utf-8")

    ctrl_buf = io.BytesIO()
    with tarfile.open(fileobj=ctrl_buf, mode="w:gz", format=tarfile.GNU_FORMAT) as tf:
        _add_bytes_to_tar(tf, "./control", control_text, mode=0o644)
        _add_bytes_to_tar(tf, "./postinst", postinst, mode=0o755)
    control_tar_gz = ctrl_buf.getvalue()

    deb_bytes = b"!<arch>\n"
    deb_bytes += _ar_entry("debian-binary", b"2.0\n")
    deb_bytes += _ar_entry("control.tar.gz", control_tar_gz)
    deb_bytes += _ar_entry("data.tar.gz", data_tar_gz)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(deb_bytes)
    return output_path


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent
    out = root / "dist" / f"{PKG_NAME}_{VERSION}_all.deb"
    built = build_deb(root, out)
    print(f"Built Debian package: {built} ({built.stat().st_size:,} bytes)")

#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"

echo "=== TahtaKalem Native Linux Kurulumu ==="

if ! python3 -c "import PyQt6" 2>/dev/null; then
    echo "PyQt6 bulunamadı; sistem paket yöneticisi kontrol ediliyor..."
    if command -v apt-get >/dev/null 2>&1; then
        sudo apt-get update
        sudo apt-get install -y python3-pyqt6 libxfixes3
    elif command -v dnf >/dev/null 2>&1; then
        sudo dnf install -y python3-pyqt6 libXfixes
    elif command -v pacman >/dev/null 2>&1; then
        sudo pacman -Sy --noconfirm python-pyqt6 libxfixes
    else
        python3 -m pip install --user PyQt6
    fi
fi

INSTALL_ROOT="/usr/lib/tahta-kalem"
sudo rm -rf "$INSTALL_ROOT"
sudo mkdir -p "$INSTALL_ROOT"
sudo cp -r "$PROJECT_DIR/tahta_kalem" "$INSTALL_ROOT/"

sudo tee /usr/bin/tahta-kalem >/dev/null <<'EOF'
#!/usr/bin/env bash
export PYTHONPATH="/usr/lib/tahta-kalem${PYTHONPATH:+:$PYTHONPATH}"
if [ -n "${DISPLAY:-}" ] && [ -z "${QT_QPA_PLATFORM:-}" ]; then
    export QT_QPA_PLATFORM=xcb
fi
exec python3 -m tahta_kalem "$@"
EOF
sudo chmod 0755 /usr/bin/tahta-kalem

for sz in 16 24 32 48 64 128 256; do
    src="$PROJECT_DIR/tahta_kalem/assets/ui/tahta-kalem-${sz}.png"
    [ -f "$src" ] || src="$PROJECT_DIR/tahta_kalem/assets/ui/tahta-kalem.png"
    sudo install -Dm644 "$src" "/usr/share/icons/hicolor/${sz}x${sz}/apps/tahta-kalem.png"
done
sudo install -Dm644 "$PROJECT_DIR/tahta_kalem/assets/ui/tahta-kalem.png" \
    /usr/share/pixmaps/tahta-kalem.png
sudo install -Dm644 "$SCRIPT_DIR/tahta-kalem.desktop" \
    /usr/share/applications/tahta-kalem.desktop
sudo install -Dm644 "$SCRIPT_DIR/io.github.tarikerenaksu.TahtaKalem.metainfo.xml" \
    /usr/share/metainfo/io.github.tarikerenaksu.TahtaKalem.metainfo.xml
sudo install -Dm644 "$SCRIPT_DIR/tahta-kalem-mime.xml" \
    /usr/share/mime/packages/tahta-kalem.xml

if command -v update-desktop-database >/dev/null 2>&1; then
    sudo update-desktop-database /usr/share/applications || true
fi
if command -v update-mime-database >/dev/null 2>&1; then
    sudo update-mime-database /usr/share/mime || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    sudo gtk-update-icon-cache -f -t /usr/share/icons/hicolor || true
fi

echo "Kurulum tamamlandı! Uygulama menüsünden 'TahtaKalem'i açabilir veya terminalde 'tahta-kalem' yazabilirsiniz."

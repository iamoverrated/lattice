#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
APP_ID="network.reticulum.Lattice"
EXEC_PATH="$REPO_ROOT/desktop/.venv/bin/reticulum-desktop"
SVG_SRC="$REPO_ROOT/packaging/linux/${APP_ID}.svg"

if [ ! -x "$EXEC_PATH" ]; then
    echo "desktop/.venv not found; creating venv and installing Lattice..."
    python3 -m venv --system-site-packages "$REPO_ROOT/desktop/.venv"
    "$REPO_ROOT/desktop/.venv/bin/pip" install -e "$REPO_ROOT/backend" -e "$REPO_ROOT/desktop"
fi

APPS_DIR="$HOME/.local/share/applications"
HICOLOR_DIR="$HOME/.local/share/icons/hicolor"
SCALABLE_DIR="$HICOLOR_DIR/scalable/apps"
mkdir -p "$APPS_DIR" "$SCALABLE_DIR"

cp "$SVG_SRC" "$SCALABLE_DIR/${APP_ID}.svg"

# Render crisp PNGs for small KDE menu / panel sizes when PySide6.QtSvg is available
if "$REPO_ROOT/desktop/.venv/bin/python" -c "import PySide6.QtSvg" >/dev/null 2>&1; then
    "$REPO_ROOT/desktop/.venv/bin/python" - "$SVG_SRC" "$HICOLOR_DIR" "$APP_ID" <<'PY'
import sys
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication, QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

app = QGuiApplication.instance() or QGuiApplication(["icon-gen"])
svg_path, hicolor_dir, app_id = sys.argv[1], Path(sys.argv[2]), sys.argv[3]
renderer = QSvgRenderer(svg_path)
for size in (16, 24, 32, 48, 64, 128):
    out_dir = hicolor_dir / f"{size}x{size}" / "apps"
    out_dir.mkdir(parents=True, exist_ok=True)
    img = QImage(size, size, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.transparent)
    painter = QPainter(img)
    renderer.render(painter)
    painter.end()
    img.save(str(out_dir / f"{app_id}.png"))
PY
else
    echo "Warning: PySide6.QtSvg not found; installed scalable SVG icon only."
fi

sed -e "s|^Exec=.*|Exec=${EXEC_PATH}|" \
    -e "s|^Icon=.*|Icon=${APP_ID}|" \
    "$REPO_ROOT/packaging/linux/${APP_ID}.desktop" \
    > "$APPS_DIR/${APP_ID}.desktop"

if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -f -t "$HICOLOR_DIR" >/dev/null 2>&1 || true
fi
if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$APPS_DIR" || true
fi
rm -f "$HOME/.cache/icon-cache.kcache"
if command -v kbuildsycoca6 >/dev/null 2>&1; then
    kbuildsycoca6 --noincremental >/dev/null 2>&1 || true
fi

echo "Installed Lattice icon sizes (16..128 + scalable) and desktop entry."

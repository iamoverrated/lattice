#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$REPO_ROOT"

LOWRAM=false
HEADLESS=false
INSTALL_DESKTOP=false
ALLOW_PIP_PYSIDE6=false
INSTALL_SYSTEMD=false

for arg in "$@"; do
    case "$arg" in
        --lowram|--software)
            LOWRAM=true
            ;;
        --headless)
            HEADLESS=true
            ;;
        --desktop)
            INSTALL_DESKTOP=true
            ;;
        --systemd)
            INSTALL_SYSTEMD=true
            ;;
        --pip-pyside6)
            ALLOW_PIP_PYSIDE6=true
            ;;
        -h|--help)
            cat <<'EOF'
Usage: ./packaging/linux/install-rpi.sh [OPTIONS]

Options:
  --lowram, --software  Install ~/.local/bin/lattice-lowram (QT_QUICK_BACKEND=software)
  --headless            Install backend only (no Qt6/PySide6 required)
  --desktop             Also install application menu icon and .desktop launcher
  --systemd             Install & enable user systemd service (lattice-backend.service)
  --pip-pyside6         Allow pip to install PySide6 if system packages are absent
  -h, --help            Show this help message
EOF
            exit 0
            ;;
        *)
            echo "Unknown option: $arg (use --help for usage)" >&2
            exit 1
            ;;
    esac
done

if ! python3 -m venv --help >/dev/null 2>&1; then
    echo "Error: python3-venv is not available." >&2
    echo "Install it first:  sudo apt update && sudo apt install -y python3-venv" >&2
    exit 1
fi

ARCH="$(uname -m)"
if [ "$HEADLESS" = false ] && [ "$ALLOW_PIP_PYSIDE6" = false ]; then
    if ! python3 -c "import PySide6.QtQml, PySide6.QtQuickControls2, PySide6.QtWidgets, PySide6.QtWebSockets" >/dev/null 2>&1; then
        if [ "$ARCH" = "aarch64" ] || [ "${ARCH#arm}" != "$ARCH" ]; then
            echo "System PySide6/Qt6 QML modules were not found." >&2
            echo "On Raspberry Pi OS / Debian ARM, install distro packages first so pip does not try to build Qt:" >&2
            echo "  sudo apt update && sudo apt install -y \\" >&2
            echo "    python3-pyside6.qtcore python3-pyside6.qtgui python3-pyside6.qtwidgets \\" >&2
            echo "    python3-pyside6.qtqml python3-pyside6.qtquick python3-pyside6.qtquickcontrols2 \\" >&2
            echo "    python3-pyside6.qtwebsockets python3-pyside6.qtsvg \\" >&2
            echo "    qml6-module-qtquick-controls qml6-module-qtquick-dialogs qml6-module-qtquick-layouts" >&2
            echo "" >&2
            echo "Or re-run with --headless (backend only) or --pip-pyside6." >&2
            exit 1
        fi
    fi
fi

echo "1. Creating venv using system site-packages..."
python3 -m venv --system-site-packages desktop/.venv

echo "2. Installing Lattice..."
desktop/.venv/bin/pip install --upgrade pip
if [ "$HEADLESS" = true ]; then
    desktop/.venv/bin/pip install -e ./backend
    echo ""
    echo "Done! Start the headless backend on your Raspberry Pi:"
    echo "  $REPO_ROOT/desktop/.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000"
    echo "Connect from a desktop client:"
    echo "  RETICULUM_SERVER_URL=http://<pi-ip>:8000 reticulum-desktop"
else
    desktop/.venv/bin/pip install -e ./backend -e ./desktop
    if [ "$INSTALL_DESKTOP" = true ]; then
        "$REPO_ROOT/packaging/linux/install-kde-desktop.sh"
    fi
    if [ "$LOWRAM" = true ]; then
        WRAPPER="$HOME/.local/bin/lattice-lowram"
        mkdir -p "$HOME/.local/bin"
        cat > "$WRAPPER" <<EOF
#!/usr/bin/env bash
export QT_QUICK_BACKEND=software
exec "$REPO_ROOT/desktop/.venv/bin/reticulum-desktop" "\$@"
EOF
        chmod +x "$WRAPPER"
        echo "Installed low-RAM software-rendered launcher: $WRAPPER"
    else
        echo "Done! Launch Lattice with:"
        echo "  $REPO_ROOT/desktop/.venv/bin/reticulum-desktop"
    fi
    echo ""
    echo "Tip (Headless Pi Node + Remote Client):"
    echo "  Run backend only on Pi:  $REPO_ROOT/desktop/.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000"
    echo "  Connect from desktop:    RETICULUM_SERVER_URL=http://<pi-ip>:8000 reticulum-desktop"
fi

if [ "$INSTALL_SYSTEMD" = true ]; then
    SYSTEMD_DIR="$HOME/.config/systemd/user"
    mkdir -p "$SYSTEMD_DIR"
    cat > "$SYSTEMD_DIR/lattice-backend.service" <<EOF
[Unit]
Description=Lattice Reticulum / LXMF Headless Backend
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
WorkingDirectory=$REPO_ROOT
ExecStart=$REPO_ROOT/desktop/.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000
Restart=on-failure
RestartSec=5

[Install]
WantedBy=default.target
EOF
    if command -v systemctl >/dev/null 2>&1; then
        systemctl --user daemon-reload || true
        systemctl --user enable --now lattice-backend.service || true
        echo ""
        echo "Installed & started user service: lattice-backend.service"
        echo "To keep it running when logged out (recommended on headless Pi):"
        echo "  sudo loginctl enable-linger $USER"
    else
        echo "Wrote $SYSTEMD_DIR/lattice-backend.service (systemctl not found)."
    fi
fi

if ! id -nG "$USER" | grep -qw dialout; then
    echo ""
    echo "Note: For USB LoRa RNode serial access, add your user to dialout and re-login:"
    echo "  sudo usermod -aG dialout $USER"
fi

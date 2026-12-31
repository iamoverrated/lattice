# Lattice

A standalone Qt 6 / QML desktop client for Reticulum (RNS), NomadNet, and LXMF, with an optional Docker web UI if you want to run it headless on a server.

![Lattice Node Directory](docs/screenshots/directory.png)

## What it does

- **Node Directory & Network Inspector:** Discovers `nomadnetwork.node`, `lxmf.delivery`, and `lxmf.propagation` announces into SQLite with live WebSocket updates, plus a Network Inspector showing active interfaces, RX/TX traffic, link state, hop count, and paths.
- **Micron Browser & Offline Pinning:** Browses Micron (`.mu`) pages in a native QML RichText view with tabs, history, bookmarks, offline site pinning, inline forms, dynamic auto-refresh (`{target`seconds}`), and automatic `link.identify()`.
- **Personal Node Hosting:** Optionally serve a local folder of `.mu` pages and downloadable files directly from Lattice as a NomadNet node.
- **File Transfers:** Queues and downloads files via Reticulum's Resource API with live progress and `Save As...` (plus inline previews in the web UI).
- **LXMF Messaging & Identity:** Sends and receives LXMF messages with rich attachments (images, files, audio), delivery states, propagation node sync, friends/block lists, system tray & desktop notifications, QR identity sharing, and encrypted identity backup/import.
- **Guided Setup & Themes:** Includes a guided Reticulum interface & USB RNode wizard, shared `rnsd` detection, and 4 retrofuture themes (YoRHa, Bunker, Platinum, Graphite).

## Screenshots

| Micron Browser | LXMF Chat |
| :---: | :---: |
| ![Lattice Browser](docs/screenshots/browser.png) | ![Lattice Chat](docs/screenshots/chat.png) |

## Install

### Pre-built Releases (Windows, macOS, Linux)
Download the latest release from GitHub Releases:
- **Windows:** `lattice-windows-x64-setup.exe` (installer) or `lattice-windows-x64.zip` (portable)
- **macOS (Apple Silicon):** `lattice-macos-arm64.dmg`
- **Linux (x64):** `lattice-linux-x64.deb` (Debian/Ubuntu), `lattice-0.2.0.flatpak` (Flatpak), or `lattice-linux-x64.tar.gz` (portable)

### Flatpak (Linux / Fedora KDE)
```bash
flatpak install --user lattice-0.2.0.flatpak
flatpak run network.reticulum.Lattice
```

Or build the `.flatpak` bundle yourself:
```bash
./packaging/flatpak/build-bundle.sh
```

### From source (standalone desktop)
```bash
python3 -m venv --system-site-packages desktop/.venv
desktop/.venv/bin/pip install -e ./backend -e ./desktop
desktop/.venv/bin/reticulum-desktop
```

To add it to your Linux application launcher (KDE, GNOME, Wayfire, LXQt):
```bash
./packaging/linux/install-kde-desktop.sh
```

### Raspberry Pi / Low-RAM Linux (ARM64)
```bash
./packaging/linux/install-rpi.sh            # Desktop (reuses distro PySide6)
./packaging/linux/install-rpi.sh --lowram   # Software rendering for 512MB-1GB Pis
./packaging/linux/install-rpi.sh --headless # Backend-only headless Pi node
```

### Build Windows bundle from source
```powershell
.\packaging\windows\build-windows.ps1
```

### Docker (headless backend + web UI)
```bash
docker build -t reticulum-client -f docker/Dockerfile .
docker run -d --name reticulum-client --restart unless-stopped -p 8000:8000 -v "$(pwd)/docker/data:/data:Z" reticulum-client
```
Then open `http://localhost:8000`.

## License
[MIT](LICENSE)

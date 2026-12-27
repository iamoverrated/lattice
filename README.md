# Lattice

A standalone Qt 6 / QML desktop client for Reticulum (RNS), NomadNet, and LXMF, with an optional Docker web UI if you want to run it headless on a server.

![Lattice Node Directory](docs/screenshots/directory.png)

## What it does

- Discovers `nomadnetwork.node`, `lxmf.delivery`, and `lxmf.propagation` announces into SQLite and updates the UI over WebSockets without jumping your scroll position.
- Browses Micron (`.mu`) pages in a native QML RichText view with tabs, history, bookmarks, local caching, inline forms, dynamic auto-refresh (`{target`seconds}`), and automatic `link.identify()`.
- Queues and downloads files via Reticulum's Resource API with live progress and `Save As...` (plus inline previews in the web UI).
- Sends and receives LXMF messages with a persistent identity, friends list, block list, propagation node support, 5-minute send timeout, and cancel/retry/clear controls.
- Ships with 4 retrofuture themes (YoRHa, Bunker, Platinum, Graphite) and an in-app Settings dialog for your LXMF display name and Reticulum config.

## Screenshots

| Micron Browser | LXMF Chat |
| :---: | :---: |
| ![Lattice Browser](docs/screenshots/browser.png) | ![Lattice Chat](docs/screenshots/chat.png) |

## Install

### Flatpak (Linux / Fedora KDE)
```bash
flatpak install --user lattice-0.1.1.flatpak
flatpak run network.reticulum.Lattice
```

Or build the `.flatpak` bundle yourself:
```bash
./packaging/flatpak/build-bundle.sh
```

### From source (standalone desktop)
```bash
python3 -m venv --system-site-packages desktop/.venv
desktop/.venv/bin/pip install -e desktop
desktop/.venv/bin/reticulum-desktop
```

To add it to the KDE Application Launcher:
```bash
./packaging/linux/install-kde-desktop.sh
```

### Docker (headless backend + web UI)
```bash
docker build -t reticulum-client -f docker/Dockerfile .
docker run -d --name reticulum-client --restart unless-stopped -p 8000:8000 -v "$(pwd)/docker/data:/data:Z" reticulum-client
```
Then open `http://localhost:8000`.

## License
[MIT](LICENSE)

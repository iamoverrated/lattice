# Packaging Lattice

## Fedora / Linux KDE Desktop Menu
```bash
./packaging/linux/install-kde-desktop.sh
```

## Raspberry Pi / Low-RAM Linux (ARM64)
Uses `--system-site-packages` so it reuses distro `python3-pyside6` without PyInstaller or Flatpak duplication:
```bash
./packaging/linux/install-rpi.sh
# Optional low-RAM mode (skips GPU/Mesa texture buffers on 512MB-1GB Pis):
./packaging/linux/install-rpi.sh --lowram
# Also install application menu entry & icon:
./packaging/linux/install-rpi.sh --desktop
# Headless Pi node (backend only, no Qt6/PySide6 required):
./packaging/linux/install-rpi.sh --headless
```

For an always-on headless Raspberry Pi node, run only the backend and connect remotely:
```bash
desktop/.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000
# On your desktop:
RETICULUM_SERVER_URL=http://<pi-ip>:8000 reticulum-desktop
```

## Flatpak (Linux)
```bash
./packaging/flatpak/build-bundle.sh
flatpak install --user lattice-0.2.2.flatpak
flatpak run network.reticulum.Lattice
```

## Portable Bundle & Installers (Windows / macOS / Linux via PyInstaller)

### Windows (PowerShell)
```powershell
.\packaging\windows\build-windows.ps1
```
This creates a `.venv`, builds `dist\lattice\`, and (if Inno Setup 6 is installed) compiles `lattice-windows-x64-setup.exe`.

### macOS / Linux (manual PyInstaller & `.deb`)
```bash
py -m pip install ./backend ./desktop pyinstaller  # or python3 -m pip ...
pyinstaller packaging/lattice.spec
```
On macOS this produces `dist/Lattice.app`; on Linux it writes `dist/lattice/`, which you can also package as a `.deb`:
```bash
./packaging/linux/build-deb.sh
```

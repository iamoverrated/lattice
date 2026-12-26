# Packaging Lattice

## Fedora / Linux KDE Desktop Menu
```bash
./packaging/linux/install-kde-desktop.sh
```

## Flatpak (Linux)
```bash
flatpak-builder --user --install --force-clean build-dir packaging/flatpak/network.reticulum.Lattice.yml
flatpak run network.reticulum.Lattice
```

## Portable Bundle (Linux / Windows / macOS via PyInstaller)
```bash
pip install pyinstaller
pyinstaller packaging/lattice.spec
```
The standalone bundle is written to `dist/lattice/`.

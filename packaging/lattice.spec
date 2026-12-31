# -*- mode: python ; coding: utf-8 -*-
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

ROOT = Path(SPECPATH).resolve().parent

if sys.platform == "win32":
    ICON_PATH = str(ROOT / "packaging" / "windows" / "lattice.ico")
elif sys.platform == "darwin":
    ICON_PATH = str(ROOT / "packaging" / "macos" / "lattice.icns")
else:
    ICON_PATH = str(ROOT / "packaging" / "linux" / "network.reticulum.Lattice.svg")

a = Analysis(
    [str(ROOT / "desktop" / "reticulum_desktop" / "main.py")],
    pathex=[str(ROOT / "desktop"), str(ROOT / "backend")],
    binaries=[],
    datas=[
        (str(ROOT / "desktop" / "reticulum_desktop" / "qml"), "qml"),
        (str(ROOT / "packaging" / "linux" / "network.reticulum.Lattice.svg"), "packaging/linux"),
        # RNS globs its Interfaces directory for *.py at runtime, so the files must exist on disk.
        *collect_data_files("RNS.Interfaces", include_py_files=True),
    ],
    hiddenimports=[
        "uvicorn.logging",
        "uvicorn.loops.auto",
        "uvicorn.protocols.http.auto",
        "uvicorn.protocols.websockets.auto",
        "uvicorn.lifespan.on",
        "RNS",
        "RNS.vendor.configobj",
        "LXMF",
        "cryptography",
        "cryptography.fernet",
        "PySide6.QtQuickControls2",
        "PySide6.QtWidgets",
        *collect_submodules("RNS.Interfaces"),
        *collect_submodules("app"),
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineQuick"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="lattice",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    icon=ICON_PATH,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    name="lattice",
)

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name="Lattice.app",
        icon=ICON_PATH,
        bundle_identifier="network.reticulum.Lattice",
    )

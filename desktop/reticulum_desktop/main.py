"""Entrypoint for the standalone PySide6 + QML Reticulum Desktop Client."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from PySide6.QtCore import QStandardPaths
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtQml import QQmlApplicationEngine

from reticulum_desktop.api_client import BackendClient
from reticulum_desktop.embedded_backend import EmbeddedBackend


def main() -> int:
    app = QGuiApplication(sys.argv)
    app.setOrganizationName("ReticulumClient")
    app.setApplicationName("Lattice")
    app.setApplicationDisplayName("Lattice")
    app.setDesktopFileName("network.reticulum.Lattice")

    icon_candidates = [
        Path(__file__).resolve().parents[2] / "packaging" / "linux" / "network.reticulum.Lattice.svg",
        Path.home() / ".local" / "share" / "icons" / "hicolor" / "scalable" / "apps" / "network.reticulum.Lattice.svg",
    ]
    for icon_path in icon_candidates:
        if icon_path.is_file():
            app.setWindowIcon(QIcon(str(icon_path)))
            break

    embedded: EmbeddedBackend | None = None
    remote_url = os.getenv("RETICULUM_SERVER_URL", "").strip()

    client = BackendClient(parent=app)
    if remote_url:
        client.serverUrl = remote_url
    else:
        data_dir = Path(
            QStandardPaths.writableLocation(
                QStandardPaths.StandardLocation.AppDataLocation
            )
        )
        embedded = EmbeddedBackend(data_dir=data_dir)
        client.serverUrl = embedded.start()
        app.aboutToQuit.connect(embedded.stop)

    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty("backend", client)

    qml_dir = Path(__file__).resolve().parent / "qml"
    engine.load(qml_dir / "Main.qml")

    if not engine.rootObjects():
        if embedded is not None:
            embedded.stop()
        return 1

    client.connectAll()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())

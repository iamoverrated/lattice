"""Entrypoint for the standalone PySide6 + QML Reticulum Desktop Client."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from PySide6.QtCore import QStandardPaths
from PySide6.QtGui import QAction, QIcon
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from reticulum_desktop.api_client import BackendClient
from reticulum_desktop.embedded_backend import EmbeddedBackend


def main() -> int:
    QQuickStyle.setStyle("Basic")
    app = QApplication(sys.argv)
    app.setOrganizationName("ReticulumClient")
    app.setApplicationName("Lattice")
    app.setApplicationDisplayName("Lattice")
    app.setDesktopFileName("network.reticulum.Lattice")

    app_icon = QIcon()
    icon_candidates = [
        Path(__file__).resolve().parents[2] / "packaging" / "linux" / "network.reticulum.Lattice.svg",
        Path.home() / ".local" / "share" / "icons" / "hicolor" / "scalable" / "apps" / "network.reticulum.Lattice.svg",
    ]
    for icon_path in icon_candidates:
        if icon_path.is_file():
            app_icon = QIcon(str(icon_path))
            app.setWindowIcon(app_icon)
            break

    embedded: EmbeddedBackend | None = None
    embedded_url: str = ""
    remote_url = os.getenv("RETICULUM_SERVER_URL", "").strip()

    def ensure_embedded() -> str:
        nonlocal embedded, embedded_url
        if embedded is None:
            data_dir = Path(
                QStandardPaths.writableLocation(
                    QStandardPaths.StandardLocation.AppDataLocation
                )
            )
            embedded = EmbeddedBackend(data_dir=data_dir)
            embedded_url = embedded.start()
            app.aboutToQuit.connect(embedded.stop)
        return embedded_url

    client = BackendClient(parent=app)
    client.setEmbeddedStarter(ensure_embedded)
    if remote_url:
        client.serverUrl = remote_url
    elif client.backendMode == "remote" and client.remoteServerUrl:
        client.serverUrl = client.remoteServerUrl
    else:
        client.serverUrl = ensure_embedded()

    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty("backend", client)

    qml_dir = Path(__file__).resolve().parent / "qml"
    engine.load(qml_dir / "Main.qml")

    if not engine.rootObjects():
        if embedded is not None:
            embedded.stop()
        return 1

    for arg in sys.argv[1:]:
        if arg.strip().lower().startswith("lxmf://"):
            client.openLxmfUri(arg)
            break

    root_window = engine.rootObjects()[0]

    if QSystemTrayIcon.isSystemTrayAvailable():
        app.setQuitOnLastWindowClosed(not client.minimizeToTray)
        client.minimizeToTrayChanged.connect(
            lambda: app.setQuitOnLastWindowClosed(not client.minimizeToTray)
        )
        tray = QSystemTrayIcon(app_icon, app)
        tray.setToolTip("Lattice // Reticulum Client")

        menu = QMenu()
        toggle_action = QAction("Show / Hide Lattice", menu)
        clear_action = QAction("Clear Unread", menu)
        quit_action = QAction("Quit", menu)

        def toggle_window() -> None:
            if root_window.isVisible():
                root_window.hide()
            else:
                root_window.show()
                root_window.raise_()
                root_window.requestActivate()
                client.clearUnread()

        toggle_action.triggered.connect(toggle_window)
        clear_action.triggered.connect(client.clearUnread)
        quit_action.triggered.connect(app.quit)

        menu.addAction(toggle_action)
        menu.addAction(clear_action)
        menu.addSeparator()
        menu.addAction(quit_action)
        tray.setContextMenu(menu)

        def on_tray_activated(reason: QSystemTrayIcon.ActivationReason) -> None:
            if reason == QSystemTrayIcon.ActivationReason.Trigger:
                toggle_window()

        tray.activated.connect(on_tray_activated)

        def on_unread_changed() -> None:
            n = client.unreadCount
            tray.setToolTip(f"Lattice ({n} unread)" if n > 0 else "Lattice // Reticulum Client")

        def on_inbound_notify(peer_hash: str, preview: str) -> None:
            if client.notificationsEnabled and (not root_window.isVisible() or not root_window.isActive()):
                tray.showMessage(
                    f"LXMF from {peer_hash[:12]}",
                    preview,
                    QSystemTrayIcon.MessageIcon.Information,
                    4000,
                )

        client.unreadCountChanged.connect(on_unread_changed)
        client.inboundMessageNotification.connect(on_inbound_notify)
        tray.show()

    client.connectAll()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
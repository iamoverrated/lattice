"""Qt Network & WebSocket client bridging the FastAPI backend into QML."""

from __future__ import annotations

import base64
import json
from pathlib import Path
from typing import Any

from PySide6.QtCore import (
    Property,
    QAbstractListModel,
    QByteArray,
    QModelIndex,
    QObject,
    QSettings,
    QSortFilterProxyModel,
    Qt,
    QTimer,
    QUrl,
    Signal,
    Slot,
)
from PySide6.QtGui import QDesktopServices, QGuiApplication
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest
from PySide6.QtWebSockets import QWebSocket


class NodeListModel(QAbstractListModel):
    """In-place updatable list model so QML ListView doesn't yeet your scroll back to the top on every announce."""

    DisplayNameRole = Qt.ItemDataRole.UserRole + 1
    HashRole = Qt.ItemDataRole.UserRole + 2
    HopsRole = Qt.ItemDataRole.UserRole + 3
    AnnounceCountRole = Qt.ItemDataRole.UserRole + 4
    AspectRole = Qt.ItemDataRole.UserRole + 5
    LastSeenRole = Qt.ItemDataRole.UserRole + 6

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._items: list[dict[str, Any]] = []
        self._index_by_hash: dict[str, int] = {}

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._items)

    def roleNames(self) -> dict[int, QByteArray]:
        return {
            self.DisplayNameRole: QByteArray(b"displayName"),
            self.HashRole: QByteArray(b"destinationHash"),
            self.HopsRole: QByteArray(b"hops"),
            self.AnnounceCountRole: QByteArray(b"announceCount"),
            self.AspectRole: QByteArray(b"aspect"),
            self.LastSeenRole: QByteArray(b"lastSeen"),
        }

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole) -> Any:
        if not index.isValid() or not (0 <= index.row() < len(self._items)):
            return None
        item = self._items[index.row()]
        if role == self.DisplayNameRole:
            return item.get("display_name") or ""
        if role == self.HashRole:
            return item.get("destination_hash") or ""
        if role == self.HopsRole:
            return int(item.get("hops") or 0)
        if role == self.AnnounceCountRole:
            return int(item.get("announce_count") or 1)
        if role == self.AspectRole:
            return item.get("aspect") or ""
        if role == self.LastSeenRole:
            return float(item.get("last_seen") or 0.0)
        return None

    def reset_sorted(self, items: list[dict[str, Any]]) -> None:
        self.beginResetModel()
        self._items = list(items)
        self._index_by_hash = {
            str(n.get("destination_hash")): i for i, n in enumerate(self._items)
        }
        self.endResetModel()

    def upsert_node(self, node: dict[str, Any]) -> None:
        h = str(node.get("destination_hash") or "")
        if not h:
            return
        row = self._index_by_hash.get(h)
        if row is not None and 0 <= row < len(self._items):
            self._items[row] = node
            idx = self.index(row, 0)
            self.dataChanged.emit(idx, idx)
        else:
            row = len(self._items)
            self.beginInsertRows(QModelIndex(), row, row)
            self._items.append(node)
            self._index_by_hash[h] = row
            self.endInsertRows()


class NodeFilterProxyModel(QSortFilterProxyModel):
    """Case-insensitive filter proxy over NodeListModel."""

    filterTextChanged = Signal()

    def __init__(
        self,
        source: NodeListModel,
        aspect_filter: str = "",
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self.setSourceModel(source)
        self._filter_text = ""
        self._aspect_filter = aspect_filter

    @Property(str, notify=filterTextChanged)
    def filterText(self) -> str:
        return self._filter_text

    @filterText.setter
    def filterText(self, value: str) -> None:
        cleaned = value.strip().lower()
        if cleaned != self._filter_text:
            self._filter_text = cleaned
            self.invalidateFilter()
            self.filterTextChanged.emit()

    def filterAcceptsRow(self, source_row: int, source_parent: QModelIndex) -> bool:
        src = self.sourceModel()
        if src is None:
            return True
        idx = src.index(source_row, 0, source_parent)
        if self._aspect_filter:
            aspect = str(src.data(idx, NodeListModel.AspectRole) or "")
            if aspect != self._aspect_filter:
                return False
        if not self._filter_text:
            return True
        name = str(src.data(idx, NodeListModel.DisplayNameRole) or "").lower()
        h = str(src.data(idx, NodeListModel.HashRole) or "").lower()
        return self._filter_text in name or self._filter_text in h


class BackendClient(QObject):
    """REST + WebSocket client exposed to QML."""

    serverUrlChanged = Signal()
    themeNameChanged = Signal()
    rnsConnectedChanged = Signal()
    wsConnectedChanged = Signal()
    nodesChanged = Signal()
    bookmarksChanged = Signal()
    downloadsChanged = Signal()
    lxmfIdentityChanged = Signal()
    conversationsChanged = Signal()
    messagesChanged = Signal()
    friendsChanged = Signal()
    blockedChanged = Signal()
    propagationChanged = Signal()
    settingsLoaded = Signal("QVariantMap")
    settingsSaved = Signal(bool)
    rnsDiagnosticsChanged = Signal()
    rnsInterfacesConfigChanged = Signal()
    interfaceConfigSaved = Signal(bool)
    unreadCountChanged = Signal()
    inboundMessageNotification = Signal(str, str)
    peerStampCostChanged = Signal()
    identityShareChanged = Signal()
    identityExported = Signal(str)
    identityImported = Signal(str)
    minimizeToTrayChanged = Signal()
    notificationsEnabledChanged = Signal()
    backendModeChanged = Signal()
    remoteServerUrlChanged = Signal()
    nodeHostStatusChanged = Signal()
    nodeHostPagesChanged = Signal()
    nodeHostPageLoaded = Signal(str, str)
    nodeHostPageSaved = Signal(str)
    openChatRequested = Signal()
    pinnedSitesChanged = Signal()
    pageLoaded = Signal("QVariantMap")
    pageError = Signal(str)
    statusMessage = Signal(str)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._settings = QSettings("ReticulumClient", "Desktop")
        self._server_url: str = str(
            self._settings.value("serverUrl", "http://localhost:8000")
        ).rstrip("/")
        self._backend_mode: str = str(
            self._settings.value("backendMode", "embedded")
        ).strip() or "embedded"
        if self._backend_mode not in {"embedded", "remote"}:
            self._backend_mode = "embedded"
        self._remote_server_url: str = str(
            self._settings.value("remoteServerUrl", "http://localhost:8000")
        ).rstrip("/")
        self._embedded_starter: Any = None
        self._theme_name: str = str(self._settings.value("themeName", "yorha"))
        self._minimize_to_tray: bool = str(
            self._settings.value("minimizeToTray", "true")
        ).lower() in {"1", "true", "yes"}
        self._notifications_enabled: bool = str(
            self._settings.value("notificationsEnabled", "true")
        ).lower() in {"1", "true", "yes"}
        self._rns_connected: bool = False
        self._ws_connected: bool = False
        self._nodes: list[dict[str, Any]] = []
        self._node_model = NodeListModel(self)
        self._directory_proxy = NodeFilterProxyModel(self._node_model, "nomadnetwork.node", self)
        self._rail_proxy = NodeFilterProxyModel(self._node_model, "nomadnetwork.node", self)
        self._bookmarks: list[dict[str, Any]] = []
        self._downloads: list[dict[str, Any]] = []
        self._lxmf_address: str = ""
        self._conversations: list[dict[str, Any]] = []
        self._lxmf_peers: list[dict[str, Any]] = []
        self._active_peer: str = ""
        self._messages: list[dict[str, Any]] = []
        self._friends: list[dict[str, Any]] = []
        self._blocked: list[dict[str, Any]] = []
        self._propagation_node: str = ""
        self._propagation_nodes: list[dict[str, Any]] = []
        self._rns_diagnostics: dict[str, Any] = {}
        self._rns_interfaces_config: dict[str, Any] = {}
        self._unread_count: int = 0
        self._seen_inbound_ids: set[int] = set()
        self._peer_stamp_cost: dict[str, Any] = {}
        self._identity_share: dict[str, Any] = {}
        self._node_host_status: dict[str, Any] = {}
        self._node_host_pages: list[str] = []
        self._pinned_sites: list[dict[str, Any]] = []

        self._nam = QNetworkAccessManager(self)
        self._pending_replies: set[QNetworkReply] = set()

        self._announces_ws = QWebSocket()
        self._announces_ws.connected.connect(self._on_announces_connected)
        self._announces_ws.disconnected.connect(self._on_announces_disconnected)
        self._announces_ws.textMessageReceived.connect(self._on_announces_message)

        self._downloads_ws = QWebSocket()
        self._downloads_ws.textMessageReceived.connect(self._on_downloads_message)

        self._messages_ws = QWebSocket()
        self._messages_ws.textMessageReceived.connect(self._on_messages_message)

        self._reconnect_timer = QTimer(self)
        self._reconnect_timer.setSingleShot(True)
        self._reconnect_timer.setInterval(3000)
        self._reconnect_timer.timeout.connect(self.connectStreams)

    @Property(str, notify=serverUrlChanged)
    def serverUrl(self) -> str:
        return self._server_url

    @serverUrl.setter
    def serverUrl(self, value: str) -> None:
        cleaned = value.strip().rstrip("/")
        if cleaned and cleaned != self._server_url:
            self._server_url = cleaned
            self._settings.setValue("serverUrl", cleaned)
            self.serverUrlChanged.emit()

    @Property(str, notify=themeNameChanged)
    def themeName(self) -> str:
        return self._theme_name

    @themeName.setter
    def themeName(self, value: str) -> None:
        if value != self._theme_name:
            self._theme_name = value
            self._settings.setValue("themeName", value)
            self.themeNameChanged.emit()

    @Property(bool, notify=minimizeToTrayChanged)
    def minimizeToTray(self) -> bool:
        return self._minimize_to_tray

    @minimizeToTray.setter
    def minimizeToTray(self, value: bool) -> None:
        b = bool(value)
        if b != self._minimize_to_tray:
            self._minimize_to_tray = b
            self._settings.setValue("minimizeToTray", "true" if b else "false")
            self.minimizeToTrayChanged.emit()

    @Property(bool, notify=notificationsEnabledChanged)
    def notificationsEnabled(self) -> bool:
        return self._notifications_enabled

    @notificationsEnabled.setter
    def notificationsEnabled(self, value: bool) -> None:
        b = bool(value)
        if b != self._notifications_enabled:
            self._notifications_enabled = b
            self._settings.setValue("notificationsEnabled", "true" if b else "false")
            self.notificationsEnabledChanged.emit()

    @Property(bool, notify=rnsConnectedChanged)
    def rnsConnected(self) -> bool:
        return self._rns_connected

    @Property(bool, notify=wsConnectedChanged)
    def wsConnected(self) -> bool:
        return self._ws_connected

    @Property("QVariantList", notify=nodesChanged)
    def nodes(self) -> list[dict[str, Any]]:
        return self._nodes

    @Property(QObject, constant=True)
    def directoryNodesModel(self) -> QObject:
        return self._directory_proxy

    @Property(QObject, constant=True)
    def railNodesModel(self) -> QObject:
        return self._rail_proxy

    @Property(int, notify=nodesChanged)
    def nodeCount(self) -> int:
        return self._node_model.rowCount()

    @Property("QVariantList", notify=bookmarksChanged)
    def bookmarks(self) -> list[dict[str, Any]]:
        return self._bookmarks

    @Property("QVariantList", notify=downloadsChanged)
    def downloads(self) -> list[dict[str, Any]]:
        return self._downloads

    @Property(str, notify=lxmfIdentityChanged)
    def lxmfAddress(self) -> str:
        return self._lxmf_address

    @Property("QVariantList", notify=conversationsChanged)
    def conversations(self) -> list[dict[str, Any]]:
        return self._conversations

    @Property("QVariantMap", notify=rnsDiagnosticsChanged)
    def rnsDiagnostics(self) -> dict[str, Any]:
        return self._rns_diagnostics

    @Property("QVariantMap", notify=rnsInterfacesConfigChanged)
    def rnsInterfacesConfig(self) -> dict[str, Any]:
        return self._rns_interfaces_config

    @Property(int, notify=unreadCountChanged)
    def unreadCount(self) -> int:
        return self._unread_count

    @Property("QVariantMap", notify=peerStampCostChanged)
    def peerStampCost(self) -> dict[str, Any]:
        return self._peer_stamp_cost

    @Property("QVariantMap", notify=identityShareChanged)
    def identityShare(self) -> dict[str, Any]:
        return self._identity_share

    @Property(str, notify=backendModeChanged)
    def backendMode(self) -> str:
        return self._backend_mode

    @Property(str, notify=remoteServerUrlChanged)
    def remoteServerUrl(self) -> str:
        return self._remote_server_url

    def setEmbeddedStarter(self, starter: Any) -> None:
        self._embedded_starter = starter

    @Slot(str, str)
    def applyBackendProfile(self, mode: str, remote_url: str) -> None:
        clean_mode = "remote" if str(mode).strip() == "remote" else "embedded"
        clean_remote = str(remote_url or "").strip().rstrip("/")
        if clean_mode == "remote" and not clean_remote:
            self.statusMessage.emit("Remote backend URL is required.")
            return

        self._backend_mode = clean_mode
        self._settings.setValue("backendMode", clean_mode)
        self.backendModeChanged.emit()

        if clean_remote:
            self._remote_server_url = clean_remote
            self._settings.setValue("remoteServerUrl", clean_remote)
            self.remoteServerUrlChanged.emit()

        target_url = clean_remote
        if clean_mode == "embedded":
            if self._embedded_starter is not None:
                target_url = str(self._embedded_starter()).rstrip("/")
            else:
                target_url = self._server_url

        if target_url and target_url != self._server_url:
            self.serverUrl = target_url
            self.connectAll()
            self.statusMessage.emit(
                f"Switched to {'remote' if clean_mode == 'remote' else 'embedded'} backend ({target_url})."
            )

    @Property("QVariantMap", notify=nodeHostStatusChanged)
    def nodeHostStatus(self) -> dict[str, Any]:
        return self._node_host_status

    @Property("QStringList", notify=nodeHostPagesChanged)
    def nodeHostPages(self) -> list[str]:
        return self._node_host_pages

    @Property("QVariantList", notify=pinnedSitesChanged)
    def pinnedSites(self) -> list[dict[str, Any]]:
        return self._pinned_sites

    @Property("QVariantList", notify=conversationsChanged)
    def lxmfPeers(self) -> list[dict[str, Any]]:
        return self._lxmf_peers

    @Property(str, notify=messagesChanged)
    def activePeer(self) -> str:
        return self._active_peer

    @Property("QVariantList", notify=messagesChanged)
    def messages(self) -> list[dict[str, Any]]:
        return self._messages

    @Property("QVariantList", notify=friendsChanged)
    def friends(self) -> list[dict[str, Any]]:
        return self._friends

    @Property("QVariantList", notify=blockedChanged)
    def blocked(self) -> list[dict[str, Any]]:
        return self._blocked

    @Property(str, notify=propagationChanged)
    def propagationNode(self) -> str:
        return self._propagation_node

    @Property("QVariantList", notify=propagationChanged)
    def propagationNodes(self) -> list[dict[str, Any]]:
        return self._propagation_nodes

    def _ws_url(self, path: str) -> QUrl:
        if self._server_url.startswith("https://"):
            base = "wss://" + self._server_url[len("https://") :]
        elif self._server_url.startswith("http://"):
            base = "ws://" + self._server_url[len("http://") :]
        else:
            base = "ws://" + self._server_url
        return QUrl(f"{base}{path}")

    @Slot()
    def connectAll(self) -> None:
        self.checkHealth()
        self.fetchNodes("")
        self.fetchBookmarks()
        self.fetchDownloads()
        self.fetchLxmfIdentity()
        self.fetchConversations()
        self.fetchFriends()
        self.fetchBlocked()
        self.fetchPropagation()
        self.fetchPinnedSites()
        self.fetchNodeHost()
        self.connectStreams()

    @Slot()
    def connectStreams(self) -> None:
        self._announces_ws.close()
        self._downloads_ws.close()
        self._messages_ws.close()
        self._announces_ws.open(self._ws_url("/ws/announces"))
        self._downloads_ws.open(self._ws_url("/ws/downloads"))
        self._messages_ws.open(self._ws_url("/ws/messages"))

    def _on_announces_connected(self) -> None:
        self._ws_connected = True
        self.wsConnectedChanged.emit()

    def _on_announces_disconnected(self) -> None:
        self._ws_connected = False
        self.wsConnectedChanged.emit()
        self._reconnect_timer.start()

    @staticmethod
    def _sort_nodes_stable(nodes: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return sorted(
            nodes,
            key=lambda n: (
                not bool((n.get("display_name") or "").strip()),
                (n.get("display_name") or "").strip().lower(),
                n.get("destination_hash") or "",
            ),
        )

    def _on_announces_message(self, text: str) -> None:
        try:
            msg = json.loads(text)
        except Exception:
            return
        if msg.get("type") == "snapshot" and isinstance(msg.get("nodes"), list):
            sorted_nodes = self._sort_nodes_stable(msg["nodes"])
            self._nodes = sorted_nodes
            self._node_model.reset_sorted(sorted_nodes)
            self.nodesChanged.emit()
        elif msg.get("type") == "announce" and isinstance(msg.get("node"), dict):
            node = msg["node"]
            self._node_model.upsert_node(node)
            self._nodes = self._node_model._items
            self.nodesChanged.emit()

    def _on_downloads_message(self, text: str) -> None:
        try:
            msg = json.loads(text)
        except Exception:
            return
        if msg.get("type") == "snapshot" and isinstance(msg.get("downloads"), list):
            self._downloads = msg["downloads"]
            self.downloadsChanged.emit()
        elif msg.get("type") == "download" and isinstance(msg.get("download"), dict):
            dl = msg["download"]
            dl_id = dl.get("id")
            updated = [d for d in self._downloads if d.get("id") != dl_id]
            updated.insert(0, dl)
            updated.sort(key=lambda d: d.get("created_at", 0), reverse=True)
            self._downloads = updated
            self.downloadsChanged.emit()

    def _on_messages_message(self, text: str) -> None:
        try:
            msg = json.loads(text)
        except Exception:
            return
        if msg.get("type") == "message" and isinstance(msg.get("message"), dict):
            item = msg["message"]
            if item.get("peer_hash") == self._active_peer:
                mid = item.get("id")
                updated = [m for m in self._messages if m.get("id") != mid]
                updated.append(item)
                updated.sort(key=lambda m: (m.get("timestamp", 0), m.get("id", 0)))
                self._messages = updated
                self.messagesChanged.emit()
            if item.get("direction") == "in":
                mid = item.get("id")
                if isinstance(mid, int) and mid not in self._seen_inbound_ids:
                    self._seen_inbound_ids.add(mid)
                    self._unread_count += 1
                    self.unreadCountChanged.emit()
                    preview = (item.get("content") or "").strip()
                    if not preview and item.get("attachments"):
                        preview = f"[{len(item['attachments'])} attachment(s)]"
                    self.inboundMessageNotification.emit(
                        str(item.get("peer_hash") or ""),
                        preview[:140] or "New LXMF message",
                    )
            self.fetchConversations()

    def _request(
        self,
        method: str,
        path: str,
        body: dict[str, Any] | None = None,
        on_success: Any = None,
        on_error: Any = None,
    ) -> None:
        req = QNetworkRequest(QUrl(f"{self._server_url}{path}"))
        req.setHeader(QNetworkRequest.KnownHeaders.ContentTypeHeader, "application/json")
        raw_body = QByteArray(json.dumps(body).encode("utf-8")) if body is not None else QByteArray()

        if method == "GET":
            reply = self._nam.get(req)
        elif method == "POST":
            reply = self._nam.post(req, raw_body)
        elif method == "DELETE":
            reply = self._nam.deleteResource(req)
        else:
            raise ValueError(f"Unsupported HTTP method: {method}")

        self._pending_replies.add(reply)

        def finished() -> None:
            self._pending_replies.discard(reply)
            data = bytes(reply.readAll())
            if reply.error() != QNetworkReply.NetworkError.NoError:
                err_msg = reply.errorString()
                try:
                    parsed_err = json.loads(data.decode("utf-8"))
                    if "detail" in parsed_err:
                        err_msg = str(parsed_err["detail"])
                except Exception:
                    pass
                reply.deleteLater()
                if on_error:
                    on_error(err_msg)
                return

            reply.deleteLater()
            if on_success:
                try:
                    parsed = json.loads(data.decode("utf-8")) if data else {}
                except Exception:
                    parsed = {}
                on_success(parsed)

        reply.finished.connect(finished)

    @Slot()
    def checkHealth(self) -> None:
        def ok(data: dict[str, Any]) -> None:
            rns_ok = bool((data.get("rns") or {}).get("connected"))
            if rns_ok != self._rns_connected:
                self._rns_connected = rns_ok
                self.rnsConnectedChanged.emit()

        def err(_: str) -> None:
            if self._rns_connected:
                self._rns_connected = False
                self.rnsConnectedChanged.emit()

        self._request("GET", "/api/health", on_success=ok, on_error=err)

    @Slot(str)
    def fetchNodes(self, search: str = "") -> None:
        query = f"?limit=200&search={QUrl.toPercentEncoding(search).data().decode()}" if search.strip() else "?limit=200"

        def ok(data: dict[str, Any]) -> None:
            sorted_nodes = self._sort_nodes_stable(data.get("nodes", []))
            self._nodes = sorted_nodes
            self._node_model.reset_sorted(sorted_nodes)
            self.nodesChanged.emit()

        self._request("GET", f"/api/nodes{query}", on_success=ok)

    @Slot(str, "QVariantMap", bool)
    def browse(
        self,
        address: str,
        form_data: dict[str, Any] | None = None,
        refresh: bool = False,
    ) -> None:
        payload: dict[str, Any] = {
            "address": address,
            "refresh": refresh,
        }
        if form_data:
            payload["data"] = dict(form_data)

        self._request(
            "POST",
            "/api/browse",
            body=payload,
            on_success=lambda data: self.pageLoaded.emit(data),
            on_error=lambda err: self.pageError.emit(err),
        )

    @Slot()
    def fetchBookmarks(self) -> None:
        def ok(data: dict[str, Any]) -> None:
            self._bookmarks = data.get("bookmarks", [])
            self.bookmarksChanged.emit()

        self._request("GET", "/api/bookmarks", on_success=ok)

    @Slot(str, str, "QVariantMap")
    def addBookmark(
        self,
        title: str,
        address: str,
        form_data: dict[str, Any] | None = None,
    ) -> None:
        payload: dict[str, Any] = {"title": title, "address": address}
        if form_data:
            payload["data"] = dict(form_data)

        def ok(_: dict[str, Any]) -> None:
            self.fetchBookmarks()
            self.statusMessage.emit("Bookmark saved.")

        self._request("POST", "/api/bookmarks", body=payload, on_success=ok)

    @Slot(int)
    def deleteBookmark(self, bookmark_id: int) -> None:
        self._request(
            "DELETE",
            f"/api/bookmarks/{bookmark_id}",
            on_success=lambda _: self.fetchBookmarks(),
        )

    @Slot()
    def fetchDownloads(self) -> None:
        def ok(data: dict[str, Any]) -> None:
            self._downloads = data.get("downloads", [])
            self.downloadsChanged.emit()

        self._request("GET", "/api/downloads", on_success=ok)

    @Slot(str)
    def enqueueDownload(self, address: str) -> None:
        self._request(
            "POST",
            "/api/downloads",
            body={"address": address},
            on_success=lambda _: self.fetchDownloads(),
            on_error=lambda err: self.statusMessage.emit(f"Queue failed: {err}"),
        )

    @Slot(int)
    def cancelDownload(self, download_id: int) -> None:
        self._request(
            "POST",
            f"/api/downloads/{download_id}/cancel",
            body={},
            on_success=lambda _: self.fetchDownloads(),
        )

    @Slot(int)
    def deleteDownload(self, download_id: int) -> None:
        self._request(
            "DELETE",
            f"/api/downloads/{download_id}",
            on_success=lambda _: self.fetchDownloads(),
        )

    @Slot(int, QUrl)
    def saveDownloadToFile(self, download_id: int, dest_url: QUrl) -> None:
        local_path = dest_url.toLocalFile()
        if not local_path:
            return
        req = QNetworkRequest(QUrl(f"{self._server_url}/api/downloads/{download_id}/content"))
        reply = self._nam.get(req)
        self._pending_replies.add(reply)

        def finished() -> None:
            self._pending_replies.discard(reply)
            if reply.error() == QNetworkReply.NetworkError.NoError:
                Path(local_path).write_bytes(bytes(reply.readAll()))
                self.statusMessage.emit(f"Saved to {local_path}")
            else:
                self.statusMessage.emit(f"Save failed: {reply.errorString()}")
            reply.deleteLater()

        reply.finished.connect(finished)

    @Slot(str)
    def copyToClipboard(self, text: str) -> None:
        cb = QGuiApplication.clipboard()
        if cb is not None:
            cb.setText(text)
            self.statusMessage.emit("Copied to clipboard.")

    @Slot(str)
    def openExternalUrl(self, url: str) -> None:
        QDesktopServices.openUrl(QUrl(url))

    @Slot()
    def fetchLxmfIdentity(self) -> None:
        def ok(data: dict[str, Any]) -> None:
            self._lxmf_address = str(data.get("address") or "")
            self.lxmfIdentityChanged.emit()

        self._request("GET", "/api/lxmf/identity", on_success=ok)

    @Slot()
    def announceLxmf(self) -> None:
        self._request(
            "POST",
            "/api/lxmf/announce",
            body={},
            on_success=lambda _: self.statusMessage.emit("LXMF identity announced."),
            on_error=lambda err: self.statusMessage.emit(f"Announce failed: {err}"),
        )

    @Slot()
    def fetchConversations(self) -> None:
        def ok(data: dict[str, Any]) -> None:
            self._conversations = data.get("conversations", [])
            self._lxmf_peers = data.get("peers", [])
            self.conversationsChanged.emit()

        self._request("GET", "/api/lxmf/conversations", on_success=ok)

    @Slot()
    def clearUnread(self) -> None:
        if self._unread_count != 0:
            self._unread_count = 0
            self.unreadCountChanged.emit()

    @staticmethod
    def _parse_lxmf_peer(raw: str) -> str:
        s = (raw or "").strip()
        if s.lower().startswith("lxmf://"):
            s = s[7:]
        s = s.split("?", 1)[0].split("#", 1)[0].strip().strip("/").lower()
        if len(s) == 32 and all(c in "0123456789abcdef" for c in s):
            return s
        return ""

    @Slot(str, result=bool)
    def openLxmfUri(self, uri: str) -> bool:
        peer = self._parse_lxmf_peer(uri)
        if not peer:
            return False
        self.openConversation(peer)
        self.openChatRequested.emit()
        return True

    @Slot(str)
    def openConversation(self, peer_hash: str) -> None:
        parsed = self._parse_lxmf_peer(peer_hash)
        clean = parsed if parsed else peer_hash.strip().lower()
        self._active_peer = clean
        self.clearUnread()
        self.messagesChanged.emit()

        def ok(data: dict[str, Any]) -> None:
            self._messages = data.get("messages", [])
            self.messagesChanged.emit()

        self._request("GET", f"/api/lxmf/messages/{clean}", on_success=ok)
        self.fetchStampCost(clean)

    @Slot(str, str)
    def sendLxmfMessage(self, peer_hash: str, content: str) -> None:
        self.sendLxmfMessageWithAttachment(peer_hash, content, "")

    @Slot(str, str, str)
    def sendLxmfMessageWithAttachment(
        self, peer_hash: str, content: str, file_url: str
    ) -> None:
        clean_peer = peer_hash.strip().lower()
        if not clean_peer or (not content.strip() and not file_url.strip()):
            return

        attachments: list[dict[str, Any]] = []
        if file_url.strip():
            local_path = QUrl(file_url).toLocalFile() or file_url
            p = Path(local_path)
            if p.is_file():
                ext = p.suffix.lower()
                if ext in {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp"}:
                    kind = "image"
                elif ext in {".opus", ".ogg", ".mp3", ".wav", ".m4a", ".flac"}:
                    kind = "audio"
                else:
                    kind = "file"
                attachments.append({
                    "kind": kind,
                    "filename": p.name,
                    "data_b64": base64.b64encode(p.read_bytes()).decode("ascii"),
                })

        self._request(
            "POST",
            "/api/lxmf/send",
            body={
                "peer_hash": clean_peer,
                "content": content,
                "attachments": attachments,
            },
            on_error=lambda err: self.statusMessage.emit(f"Send failed: {err}"),
        )

    @Slot(str)
    def openAttachmentUrl(self, rel_url: str) -> None:
        if not rel_url:
            return
        full = rel_url if rel_url.startswith("http") else f"{self._server_url}{rel_url}"
        QDesktopServices.openUrl(QUrl(full))

    @Slot()
    def syncPropagationNode(self) -> None:
        self._request(
            "POST",
            "/api/lxmf/propagation/sync",
            body={},
            on_success=lambda d: self.statusMessage.emit(
                f"Syncing propagation node {str(d.get('propagation_node', ''))[:12]}..."
            ),
            on_error=lambda err: self.statusMessage.emit(f"Sync failed: {err}"),
        )

    @Slot(str)
    def fetchStampCost(self, peer_hash: str) -> None:
        clean = peer_hash.strip().lower()
        if not clean:
            return

        def ok(d: dict[str, Any]) -> None:
            self._peer_stamp_cost = d
            self.peerStampCostChanged.emit()

        self._request("GET", f"/api/lxmf/stamp-cost/{clean}", on_success=ok)

    @Slot()
    def fetchIdentityShare(self) -> None:
        def ok(d: dict[str, Any]) -> None:
            self._identity_share = d
            self.identityShareChanged.emit()

        self._request("GET", "/api/lxmf/identity/share", on_success=ok)

    @Slot(str, str)
    def exportIdentityBackup(self, passphrase: str, file_url: str) -> None:
        local_path = QUrl(file_url).toLocalFile() or file_url
        if not local_path or not passphrase:
            return

        def ok(d: dict[str, Any]) -> None:
            Path(local_path).write_text(d.get("backup_text", ""), encoding="utf-8")
            self.identityExported.emit(local_path)

        self._request(
            "POST",
            "/api/lxmf/identity/export",
            body={"passphrase": passphrase},
            on_success=ok,
            on_error=lambda err: self.statusMessage.emit(f"Export failed: {err}"),
        )

    @Slot(str, str)
    def importIdentityBackup(self, file_url: str, passphrase: str) -> None:
        local_path = QUrl(file_url).toLocalFile() or file_url
        if not local_path or not passphrase:
            return
        try:
            backup_text = Path(local_path).read_text(encoding="utf-8")
        except Exception as exc:
            self.statusMessage.emit(f"Cannot read backup file: {exc}")
            return

        def ok(d: dict[str, Any]) -> None:
            self.identityImported.emit(
                f"Restored identity {d.get('address', '')[:12]}... Restart Lattice to activate."
            )

        self._request(
            "POST",
            "/api/lxmf/identity/import",
            body={"backup_text": backup_text, "passphrase": passphrase},
            on_success=ok,
            on_error=lambda err: self.statusMessage.emit(f"Import failed: {err}"),
        )

    @Slot(int)
    def cancelLxmfMessage(self, message_id: int) -> None:
        self._request("POST", f"/api/lxmf/messages/{message_id}/cancel", body={})

    @Slot(int)
    def retryLxmfMessage(self, message_id: int) -> None:
        self._request(
            "POST",
            f"/api/lxmf/messages/{message_id}/retry",
            body={},
            on_error=lambda err: self.statusMessage.emit(f"Retry failed: {err}"),
        )

    @Slot(str)
    def clearConversation(self, peer_hash: str) -> None:
        clean = peer_hash.strip().lower()
        if not clean:
            return

        def ok(_: dict[str, Any]) -> None:
            if self._active_peer == clean:
                self._messages = []
                self.messagesChanged.emit()
            self.fetchConversations()

        self._request("DELETE", f"/api/lxmf/messages/{clean}", on_success=ok)

    @Slot()
    def fetchFriends(self) -> None:
        self._request(
            "GET",
            "/api/lxmf/friends",
            on_success=lambda d: self._set_friends(d.get("friends", [])),
        )

    def _set_friends(self, items: list[dict[str, Any]]) -> None:
        self._friends = items
        self.friendsChanged.emit()

    @Slot(str, str)
    def addFriend(self, peer_hash: str, alias: str = "") -> None:
        self._request(
            "POST",
            "/api/lxmf/friends",
            body={"peer_hash": peer_hash.strip().lower(), "alias": alias},
            on_success=lambda _: (self.fetchFriends(), self.fetchConversations()),
        )

    @Slot(str)
    def removeFriend(self, peer_hash: str) -> None:
        self._request(
            "DELETE",
            f"/api/lxmf/friends/{peer_hash.strip().lower()}",
            on_success=lambda _: (self.fetchFriends(), self.fetchConversations()),
        )

    @Slot()
    def fetchBlocked(self) -> None:
        self._request(
            "GET",
            "/api/lxmf/blocked",
            on_success=lambda d: self._set_blocked(d.get("blocked", [])),
        )

    def _set_blocked(self, items: list[dict[str, Any]]) -> None:
        self._blocked = items
        self.blockedChanged.emit()

    @Slot(str)
    def blockPeer(self, peer_hash: str) -> None:
        clean = peer_hash.strip().lower()
        self._request(
            "POST",
            "/api/lxmf/blocked",
            body={"peer_hash": clean, "reason": "Blocked by user"},
            on_success=lambda _: (self.fetchBlocked(), self.fetchConversations()),
        )

    @Slot(str)
    def unblockPeer(self, peer_hash: str) -> None:
        self._request(
            "DELETE",
            f"/api/lxmf/blocked/{peer_hash.strip().lower()}",
            on_success=lambda _: (self.fetchBlocked(), self.fetchConversations()),
        )

    @Slot()
    def fetchPropagation(self) -> None:
        def ok(d: dict[str, Any]) -> None:
            self._propagation_node = d.get("propagation_node") or ""
            self._propagation_nodes = d.get("nodes", [])
            self.propagationChanged.emit()

        self._request("GET", "/api/lxmf/propagation", on_success=ok)

    @Slot(str)
    def setPropagationNode(self, node_hash: str) -> None:
        self._request(
            "POST",
            "/api/lxmf/propagation",
            body={"node_hash": node_hash.strip()},
            on_success=lambda _: self.fetchPropagation(),
        )

    @Slot()
    def fetchSettings(self) -> None:
        self._request(
            "GET",
            "/api/settings",
            on_success=lambda d: self.settingsLoaded.emit(d),
        )

    @Slot(str, str)
    def saveSettings(self, lxmf_display_name: str, rns_config_text: str) -> None:
        self._request(
            "POST",
            "/api/settings",
            body={
                "lxmf_display_name": lxmf_display_name,
                "rns_config_text": rns_config_text,
            },
            on_success=lambda d: self.settingsSaved.emit(bool(d.get("restart_required", False))),
        )

    @Slot(str, bool, bool, int, int)
    def saveStructuredSettings(
        self,
        lxmf_display_name: str,
        enable_transport: bool,
        share_instance: bool,
        shared_instance_port: int,
        loglevel: int,
    ) -> None:
        self._request(
            "POST",
            "/api/settings",
            body={
                "lxmf_display_name": lxmf_display_name,
                "reticulum": {
                    "enable_transport": bool(enable_transport),
                    "share_instance": bool(share_instance),
                    "shared_instance_port": int(shared_instance_port),
                    "loglevel": int(loglevel),
                },
            },
            on_success=lambda d: self.settingsSaved.emit(bool(d.get("restart_required", False))),
        )

    @Slot()
    def fetchDiagnostics(self) -> None:
        def ok(d: dict[str, Any]) -> None:
            self._rns_diagnostics = d
            self.rnsDiagnosticsChanged.emit()

        self._request("GET", "/api/rns/diagnostics", on_success=ok)

    @Slot()
    def fetchInterfacesConfig(self) -> None:
        def ok(d: dict[str, Any]) -> None:
            self._rns_interfaces_config = d
            self.rnsInterfacesConfigChanged.emit()

        self._request("GET", "/api/rns/interfaces", on_success=ok)

    @Slot(str, str, bool, "QVariantMap")
    def saveInterfaceConfig(
        self,
        name: str,
        iface_type: str,
        enabled: bool,
        fields: dict[str, Any],
    ) -> None:
        def ok(d: dict[str, Any]) -> None:
            self._rns_interfaces_config = d
            self.rnsInterfacesConfigChanged.emit()
            self.interfaceConfigSaved.emit(bool(d.get("restart_required", True)))
            self.fetchDiagnostics()

        self._request(
            "POST",
            "/api/rns/interfaces",
            body={
                "name": name,
                "type": iface_type,
                "enabled": enabled,
                "fields": dict(fields),
            },
            on_success=ok,
        )

    @Slot(str)
    def deleteInterfaceConfig(self, name: str) -> None:
        def ok(d: dict[str, Any]) -> None:
            self._rns_interfaces_config = d
            self.rnsInterfacesConfigChanged.emit()
            self.interfaceConfigSaved.emit(bool(d.get("restart_required", True)))
            self.fetchDiagnostics()

        self._request(
            "DELETE",
            f"/api/rns/interfaces/{name}",
            on_success=ok,
        )

    @Slot()
    def fetchNodeHost(self) -> None:
        def ok(d: dict[str, Any]) -> None:
            self._node_host_status = d
            self.nodeHostStatusChanged.emit()

        self._request("GET", "/api/node-host", on_success=ok)

    @Slot(bool, str, str, str)
    def saveNodeHost(
        self, enabled: bool, node_name: str, pages_dir: str, files_dir: str
    ) -> None:
        def ok(d: dict[str, Any]) -> None:
            self._node_host_status = d
            self.nodeHostStatusChanged.emit()
            self.statusMessage.emit(
                "Personal NomadNet node started." if d.get("running") else "Personal NomadNet node updated."
            )

        self._request(
            "POST",
            "/api/node-host",
            body={
                "enabled": bool(enabled),
                "node_name": node_name,
                "pages_dir": pages_dir,
                "files_dir": files_dir,
            },
            on_success=ok,
            on_error=lambda err: self.statusMessage.emit(f"Node host error: {err}"),
        )

    @Slot()
    def announceNodeHost(self) -> None:
        def ok(d: dict[str, Any]) -> None:
            self._node_host_status = d
            self.nodeHostStatusChanged.emit()
            self.statusMessage.emit("Personal NomadNet node announced.")

        self._request("POST", "/api/node-host/announce", body={}, on_success=ok)

    @Slot(str)
    def openLocalFolder(self, path: str) -> None:
        clean = (path or "").strip()
        if not clean:
            self.statusMessage.emit("Folder path is empty.")
            return
        p = Path(clean)
        p.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(p)))

    @Slot()
    def fetchNodeHostPages(self) -> None:
        def ok(d: dict[str, Any]) -> None:
            self._node_host_pages = list(d.get("pages", []))
            self.nodeHostPagesChanged.emit()

        self._request("GET", "/api/node-host/pages", on_success=ok)

    @Slot(str)
    def loadNodeHostPage(self, path: str) -> None:
        clean = (path or "").strip()
        if not clean:
            return
        q = QUrl.toPercentEncoding(clean).data().decode("ascii")

        def ok(d: dict[str, Any]) -> None:
            self.nodeHostPageLoaded.emit(str(d.get("path", clean)), str(d.get("content", "")))

        self._request(
            "GET",
            f"/api/node-host/page?path={q}",
            on_success=ok,
            on_error=lambda err: self.statusMessage.emit(f"Failed to load page: {err}"),
        )

    @Slot(str, str)
    def saveNodeHostPage(self, path: str, content: str) -> None:
        clean = (path or "").strip()
        if not clean:
            self.statusMessage.emit("Page filename is required.")
            return

        def ok(d: dict[str, Any]) -> None:
            saved_path = str(d.pop("path", clean))
            self._node_host_status = d
            self.nodeHostStatusChanged.emit()
            self.fetchNodeHostPages()
            self.nodeHostPageSaved.emit(saved_path)
            self.statusMessage.emit(f"Saved {saved_path}.")

        self._request(
            "POST",
            "/api/node-host/page",
            body={"path": clean, "content": content},
            on_success=ok,
            on_error=lambda err: self.statusMessage.emit(f"Failed to save page: {err}"),
        )

    @Slot()
    def fetchPinnedSites(self) -> None:
        def ok(d: dict[str, Any]) -> None:
            self._pinned_sites = d.get("pinned", [])
            self.pinnedSitesChanged.emit()

        self._request("GET", "/api/pinned", on_success=ok)

    @Slot(str, str)
    def pinSite(self, title: str, address: str) -> None:
        if not address.strip():
            return
        self._request(
            "POST",
            "/api/pinned",
            body={"title": title.strip() or address.strip(), "address": address.strip()},
            on_success=lambda _: self.fetchPinnedSites(),
            on_error=lambda err: self.statusMessage.emit(f"Pin failed: {err}"),
        )

    @Slot(int)
    def unpinSite(self, site_id: int) -> None:
        self._request(
            "DELETE",
            f"/api/pinned/{site_id}",
            on_success=lambda _: self.fetchPinnedSites(),
        )

    @Slot()
    def syncPinnedSites(self) -> None:
        def ok(d: dict[str, Any]) -> None:
            self._pinned_sites = d.get("pinned", [])
            self.pinnedSitesChanged.emit()
            self.statusMessage.emit(
                f"Synced {d.get('synced', 0)} pinned site(s)."
            )

        self._request("POST", "/api/pinned/sync", body={}, on_success=ok)

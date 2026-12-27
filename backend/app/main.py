"""FastAPI entrypoint, REST API, and WebSocket hub for Reticulum Client."""

from __future__ import annotations

import asyncio
import logging
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.db import Database
from app.downloads import DownloadManager
from app.lxmf_service import LXMFService
from app.micron import parse_micron, parse_micron_ast
from app.rns_service import RNSService, parse_rns_address

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

DEFAULT_WEB_DIR = Path(__file__).resolve().parents[2] / "web"


class BrowseRequest(BaseModel):
    address: str = Field(..., min_length=1, max_length=512)
    data: dict[str, Any] | None = None
    refresh: bool = False
    cache_ttl: int = Field(default=300, ge=0, le=86400)


class BookmarkCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    address: str = Field(..., min_length=1, max_length=512)
    data: dict[str, Any] | None = None


class MicronPreviewRequest(BaseModel):
    source: str
    current_node: str | None = None


class DownloadCreate(BaseModel):
    address: str = Field(..., min_length=1, max_length=512)


class LXMFMessageCreate(BaseModel):
    peer_hash: str = Field(..., min_length=32, max_length=64)
    content: str = Field(..., min_length=1, max_length=16384)
    title: str = Field(default="", max_length=256)


class FriendCreate(BaseModel):
    peer_hash: str = Field(..., min_length=32, max_length=64)
    alias: str = Field(default="", max_length=128)


class BlockCreate(BaseModel):
    peer_hash: str = Field(..., min_length=32, max_length=64)
    reason: str = Field(default="", max_length=256)


class PropagationUpdate(BaseModel):
    node_hash: str | None = Field(default=None, max_length=64)


class SettingsUpdate(BaseModel):
    lxmf_display_name: str | None = Field(default=None, max_length=128)
    rns_config_text: str | None = Field(default=None, max_length=32768)


class AnnounceConnectionManager:
    """Tracks active WebSocket subscribers and broadcasts live node announces."""

    def __init__(self) -> None:
        self._connections: set[WebSocket] = set()
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self._connections.add(websocket)

    async def disconnect(self, websocket: WebSocket) -> None:
        async with self._lock:
            self._connections.discard(websocket)

    async def broadcast(self, payload: dict[str, Any]) -> None:
        async with self._lock:
            targets = list(self._connections)

        stale: list[WebSocket] = []
        for ws in targets:
            try:
                await ws.send_json(payload)
            except Exception:
                stale.append(ws)

        if stale:
            async with self._lock:
                for ws in stale:
                    self._connections.discard(ws)


def create_app(
    db_path: str | None = None,
    rns_config_dir: str | None = None,
    aspect_filter: str | None = None,
    web_dir: Path | None = None,
    downloads_dir: str | None = None,
    lxmf_dir: str | None = None,
    enable_rns: bool = True,
) -> FastAPI:
    """Application factory for FastAPI (supports testing with custom paths)."""
    resolved_db_path = db_path or os.getenv("DB_PATH", "./data/client.db")
    resolved_rns_dir = rns_config_dir or os.getenv("RNS_CONFIG_DIR") or None
    resolved_aspect = aspect_filter or os.getenv("RNS_ASPECT_FILTER", "nomadnetwork.node")
    resolved_web_dir = web_dir or Path(os.getenv("WEB_DIR", str(DEFAULT_WEB_DIR)))
    resolved_downloads_dir = downloads_dir or os.getenv(
        "DOWNLOADS_DIR",
        str(Path(resolved_db_path).parent / "downloads"),
    )
    resolved_lxmf_dir = lxmf_dir or os.getenv(
        "LXMF_DIR",
        str(Path(resolved_db_path).parent / "lxmf"),
    )

    db = Database(resolved_db_path)
    ws_manager = AnnounceConnectionManager()
    download_ws_manager = AnnounceConnectionManager()
    message_ws_manager = AnnounceConnectionManager()

    async def handle_announce(event: dict[str, Any]) -> None:
        stored = await asyncio.to_thread(
            db.upsert_node,
            event["destination_hash"],
            event["display_name"],
            event["hops"],
            event["last_seen"],
            event.get("aspect", resolved_aspect),
            event.get("raw_app_data"),
        )
        await ws_manager.broadcast({"type": "announce", "node": stored})

    rns_service = RNSService(
        config_dir=resolved_rns_dir,
        aspect_filter=resolved_aspect,
        on_announce_coro=handle_announce,
    )

    async def handle_download_update(record: dict[str, Any]) -> None:
        await download_ws_manager.broadcast({"type": "download", "download": record})

    download_manager = DownloadManager(
        db=db,
        rns_service=rns_service,
        downloads_dir=resolved_downloads_dir,
        on_update=handle_download_update,
    )

    async def handle_lxmf_inbound(event: dict[str, Any]) -> None:
        if await asyncio.to_thread(db.is_blocked, event["peer_hash"]):
            return
        stored = await asyncio.to_thread(
            db.add_message,
            event["peer_hash"],
            "in",
            event["content"],
            event["timestamp"],
            event.get("title", ""),
            "received",
            event.get("message_hash"),
        )
        await message_ws_manager.broadcast({"type": "message", "message": stored})

    async def handle_lxmf_status(
        message_id: int,
        status: str,
        msg_hash: str | None,
    ) -> None:
        updated = await asyncio.to_thread(
            db.update_message_status,
            message_id,
            status,
            msg_hash,
        )
        if updated is not None:
            await message_ws_manager.broadcast({"type": "message", "message": updated})

    lxmf_service = LXMFService(
        storage_dir=resolved_lxmf_dir,
        display_name=os.getenv("LXMF_DISPLAY_NAME", "Reticulum Client"),
        on_message=handle_lxmf_inbound,
        on_status=handle_lxmf_status,
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        db.init_db()
        db.fail_stale_sending_messages()
        saved_prop = db.get_setting("lxmf_propagation_node")
        if saved_prop:
            lxmf_service.set_propagation_node(saved_prop)
        saved_name = db.get_setting("lxmf_display_name")
        if saved_name:
            lxmf_service.display_name = saved_name

        app.state.db = db
        app.state.ws_manager = ws_manager
        app.state.download_ws_manager = download_ws_manager
        app.state.message_ws_manager = message_ws_manager
        app.state.rns_service = rns_service
        app.state.lxmf_service = lxmf_service
        app.state.download_manager = download_manager
        app.state.handle_announce = handle_announce
        app.state.handle_lxmf_inbound = handle_lxmf_inbound

        loop = asyncio.get_running_loop()
        download_manager.start(loop)
        if enable_rns:
            rns_service.start(loop)
            lxmf_service.start(loop)

        try:
            yield
        finally:
            await download_manager.stop()
            lxmf_service.stop()
            rns_service.stop()
            db.close()

    app = FastAPI(
        title="Modern Reticulum (RNS) Client",
        version="0.1.2",
        lifespan=lifespan,
    )
    app.state.pre_lxmf_service = lxmf_service

    @app.get("/api/health")
    async def health() -> dict[str, Any]:
        total = await asyncio.to_thread(db.count_nodes)
        return {
            "status": "ok",
            "rns": rns_service.status(),
            "node_count": total,
        }

    @app.get("/api/nodes")
    async def list_nodes(
        search: str | None = Query(default=None, max_length=128),
        aspect: str | None = Query(default=None, max_length=64),
        limit: int = Query(default=200, ge=1, le=1000),
        offset: int = Query(default=0, ge=0),
    ) -> dict[str, Any]:
        nodes = await asyncio.to_thread(db.list_nodes, search, limit, offset, aspect)
        total = await asyncio.to_thread(db.count_nodes, search)
        return {"nodes": nodes, "total": total}

    @app.get("/api/nodes/{destination_hash}")
    async def get_node(destination_hash: str) -> dict[str, Any]:
        node = await asyncio.to_thread(db.get_node, destination_hash)
        if node is None:
            raise HTTPException(status_code=404, detail="Node not found")
        return node

    @app.post("/api/browse")
    async def browse_page(req: BrowseRequest) -> dict[str, Any]:
        try:
            dest_hash, page_path = parse_rns_address(req.address)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        canonical_addr = f"{dest_hash}{page_path}"
        now = time.time()
        from_cache = False
        stale = False
        raw_micron: str | None = None
        fetched_at = now

        cached = (
            await asyncio.to_thread(db.get_cached_page, canonical_addr)
            if not req.data
            else None
        )
        if (
            not req.refresh
            and not req.data
            and cached is not None
            and (now - float(cached["fetched_at"])) <= req.cache_ttl
        ):
            raw_micron = str(cached["raw_micron"])
            fetched_at = float(cached["fetched_at"])
            from_cache = True
        else:
            try:
                raw_micron = await rns_service.fetch_page(
                    destination_hash=dest_hash,
                    path=page_path,
                    data=req.data,
                )
                fetched_at = time.time()
                if not req.data:
                    await asyncio.to_thread(
                        db.save_cached_page,
                        canonical_addr,
                        raw_micron,
                        fetched_at,
                    )
            except Exception as exc:
                if cached is not None and not req.data:
                    raw_micron = str(cached["raw_micron"])
                    fetched_at = float(cached["fetched_at"])
                    from_cache = True
                    stale = True
                else:
                    raise HTTPException(
                        status_code=502,
                        detail=f"Failed to fetch {canonical_addr}: {exc}",
                    ) from exc

        node_info = await asyncio.to_thread(db.get_node, dest_hash)
        node_name = (node_info or {}).get("display_name") or dest_hash[:12]
        page_title = f"{node_name} — {page_path}"

        await asyncio.to_thread(db.add_history, canonical_addr, page_title, time.time())
        rendered_html = parse_micron(raw_micron, current_node=dest_hash)
        rendered_ast = parse_micron_ast(raw_micron, current_node=dest_hash)

        return {
            "address": canonical_addr,
            "destination_hash": dest_hash,
            "path": page_path,
            "title": page_title,
            "raw_micron": raw_micron,
            "html": rendered_html,
            "ast": rendered_ast,
            "from_cache": from_cache,
            "stale": stale,
            "fetched_at": fetched_at,
        }

    @app.post("/api/micron/preview")
    async def preview_micron(req: MicronPreviewRequest) -> dict[str, str]:
        return {"html": parse_micron(req.source, current_node=req.current_node)}

    @app.get("/api/bookmarks")
    async def list_bookmarks() -> dict[str, Any]:
        items = await asyncio.to_thread(db.list_bookmarks)
        return {"bookmarks": items}

    @app.post("/api/bookmarks")
    async def create_bookmark(req: BookmarkCreate) -> dict[str, Any]:
        bookmark = await asyncio.to_thread(
            db.add_bookmark,
            req.title,
            req.address,
            time.time(),
            req.data,
        )
        return bookmark

    @app.delete("/api/bookmarks/{bookmark_id}")
    async def remove_bookmark(bookmark_id: int) -> dict[str, bool]:
        deleted = await asyncio.to_thread(db.delete_bookmark, bookmark_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Bookmark not found")
        return {"deleted": True}

    @app.get("/api/history")
    async def list_history(limit: int = Query(default=100, ge=1, le=500)) -> dict[str, Any]:
        items = await asyncio.to_thread(db.list_history, limit)
        return {"history": items}

    @app.delete("/api/history")
    async def clear_history() -> dict[str, bool]:
        await asyncio.to_thread(db.clear_history)
        return {"cleared": True}

    @app.get("/api/downloads")
    async def list_downloads(limit: int = Query(default=100, ge=1, le=500)) -> dict[str, Any]:
        items = await asyncio.to_thread(db.list_downloads, limit)
        return {"downloads": items}

    @app.post("/api/downloads")
    async def enqueue_download(req: DownloadCreate) -> dict[str, Any]:
        try:
            dest_hash, remote_path = parse_rns_address(req.address)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        record = await download_manager.enqueue(dest_hash, remote_path)
        return record

    @app.post("/api/downloads/{download_id}/cancel")
    async def cancel_download(download_id: int) -> dict[str, Any]:
        record = await download_manager.cancel(download_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Download not found")
        return record

    @app.delete("/api/downloads/{download_id}")
    async def delete_download(download_id: int) -> dict[str, bool]:
        deleted = await download_manager.delete(download_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Download not found")
        return {"deleted": True}

    @app.get("/api/downloads/{download_id}/content")
    async def get_download_content(download_id: int) -> FileResponse:
        record = await asyncio.to_thread(db.get_download, download_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Download not found")
        if record["status"] != "completed" or not record.get("local_path"):
            raise HTTPException(status_code=409, detail="Download is not completed yet")
        file_path = Path(record["local_path"])
        if not file_path.is_file():
            raise HTTPException(status_code=404, detail="Downloaded file missing on disk")
        return FileResponse(
            path=file_path,
            media_type=record.get("mime_type") or "application/octet-stream",
            filename=record.get("filename") or file_path.name,
        )

    @app.websocket("/ws/downloads")
    async def ws_downloads(websocket: WebSocket) -> None:
        await download_ws_manager.connect(websocket)
        try:
            snapshot = await asyncio.to_thread(db.list_downloads, 100)
            await websocket.send_json({"type": "snapshot", "downloads": snapshot})
            while True:
                await websocket.receive_text()
        except WebSocketDisconnect:
            pass
        finally:
            await download_ws_manager.disconnect(websocket)

    @app.get("/api/lxmf/identity")
    async def lxmf_identity() -> dict[str, Any]:
        return lxmf_service.status()

    @app.post("/api/lxmf/announce")
    async def lxmf_announce() -> dict[str, bool]:
        ok = await asyncio.to_thread(lxmf_service.announce)
        if not ok:
            raise HTTPException(status_code=503, detail="LXMF is not connected")
        return {"announced": True}

    @app.get("/api/lxmf/conversations")
    async def lxmf_conversations() -> dict[str, Any]:
        conversations = await asyncio.to_thread(db.list_conversations)
        all_peers = await asyncio.to_thread(db.list_nodes, None, 200, 0, "lxmf.delivery")
        blocked = {b["peer_hash"] for b in await asyncio.to_thread(db.list_blocked)}
        peers = [p for p in all_peers if p["destination_hash"] not in blocked]
        return {"conversations": conversations, "peers": peers}

    @app.get("/api/lxmf/messages/{peer_hash}")
    async def lxmf_messages(
        peer_hash: str,
        limit: int = Query(default=200, ge=1, le=1000),
    ) -> dict[str, Any]:
        try:
            dest_hash, _ = parse_rns_address(peer_hash)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        msgs = await asyncio.to_thread(db.list_messages, dest_hash, limit)
        return {"peer_hash": dest_hash, "messages": msgs}

    @app.post("/api/lxmf/send")
    async def lxmf_send(req: LXMFMessageCreate) -> dict[str, Any]:
        try:
            dest_hash, _ = parse_rns_address(req.peer_hash)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        stored = await asyncio.to_thread(
            db.add_message,
            dest_hash,
            "out",
            req.content,
            time.time(),
            req.title,
            "sending",
        )
        await message_ws_manager.broadcast({"type": "message", "message": stored})

        try:
            msg_hash = await lxmf_service.send_message(
                peer_hash=dest_hash,
                content=req.content,
                title=req.title,
                message_id=int(stored["id"]),
            )
            if msg_hash:
                updated = await asyncio.to_thread(
                    db.update_message_status,
                    int(stored["id"]),
                    "sending",
                    msg_hash,
                )
                if updated is not None:
                    stored = updated
        except Exception as exc:
            failed = await asyncio.to_thread(
                db.update_message_status,
                int(stored["id"]),
                "failed",
            )
            if failed is not None:
                stored = failed
            await message_ws_manager.broadcast({"type": "message", "message": stored})
            raise HTTPException(status_code=502, detail=f"LXMF send failed: {exc}") from exc

        return stored

    @app.post("/api/lxmf/messages/{message_id}/cancel")
    async def lxmf_cancel_message(message_id: int) -> dict[str, Any]:
        msg = await asyncio.to_thread(db.get_message, message_id)
        if msg is None:
            raise HTTPException(status_code=404, detail="Message not found")
        lxmf_service.cancel_message(message_id)
        updated = await asyncio.to_thread(db.update_message_status, message_id, "cancelled")
        if updated is not None:
            await message_ws_manager.broadcast({"type": "message", "message": updated})
        return updated or msg

    @app.post("/api/lxmf/messages/{message_id}/retry")
    async def lxmf_retry_message(message_id: int) -> dict[str, Any]:
        msg = await asyncio.to_thread(db.get_message, message_id)
        if msg is None:
            raise HTTPException(status_code=404, detail="Message not found")
        updated = await asyncio.to_thread(db.update_message_status, message_id, "sending")
        if updated is not None:
            await message_ws_manager.broadcast({"type": "message", "message": updated})
        try:
            msg_hash = await lxmf_service.send_message(
                peer_hash=msg["peer_hash"],
                content=msg["content"],
                title=msg.get("title", ""),
                message_id=message_id,
            )
            if msg_hash:
                updated2 = await asyncio.to_thread(
                    db.update_message_status, message_id, "sending", msg_hash
                )
                if updated2 is not None:
                    updated = updated2
        except Exception as exc:
            failed = await asyncio.to_thread(db.update_message_status, message_id, "failed")
            if failed is not None:
                await message_ws_manager.broadcast({"type": "message", "message": failed})
            raise HTTPException(status_code=502, detail=f"LXMF retry failed: {exc}") from exc
        return updated or msg

    @app.delete("/api/lxmf/messages/{peer_hash}")
    async def lxmf_clear_conversation(peer_hash: str) -> dict[str, int]:
        try:
            dest_hash, _ = parse_rns_address(peer_hash)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        deleted = await asyncio.to_thread(db.clear_conversation, dest_hash)
        return {"deleted": deleted}

    @app.get("/api/lxmf/friends")
    async def lxmf_list_friends() -> dict[str, Any]:
        return {"friends": await asyncio.to_thread(db.list_friends)}

    @app.post("/api/lxmf/friends")
    async def lxmf_add_friend(req: FriendCreate) -> dict[str, Any]:
        try:
            dest_hash, _ = parse_rns_address(req.peer_hash)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return await asyncio.to_thread(db.add_friend, dest_hash, req.alias, time.time())

    @app.delete("/api/lxmf/friends/{peer_hash}")
    async def lxmf_remove_friend(peer_hash: str) -> dict[str, bool]:
        try:
            dest_hash, _ = parse_rns_address(peer_hash)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"deleted": await asyncio.to_thread(db.delete_friend, dest_hash)}

    @app.get("/api/lxmf/blocked")
    async def lxmf_list_blocked() -> dict[str, Any]:
        return {"blocked": await asyncio.to_thread(db.list_blocked)}

    @app.post("/api/lxmf/blocked")
    async def lxmf_block_peer(req: BlockCreate) -> dict[str, Any]:
        try:
            dest_hash, _ = parse_rns_address(req.peer_hash)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return await asyncio.to_thread(db.block_peer, dest_hash, req.reason, time.time())

    @app.delete("/api/lxmf/blocked/{peer_hash}")
    async def lxmf_unblock_peer(peer_hash: str) -> dict[str, bool]:
        try:
            dest_hash, _ = parse_rns_address(peer_hash)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"deleted": await asyncio.to_thread(db.unblock_peer, dest_hash)}

    @app.get("/api/lxmf/propagation")
    async def lxmf_get_propagation() -> dict[str, Any]:
        nodes = await asyncio.to_thread(db.list_nodes, None, 100, 0, "lxmf.propagation")
        return {
            "propagation_node": lxmf_service.propagation_node,
            "nodes": nodes,
        }

    @app.post("/api/lxmf/propagation")
    async def lxmf_set_propagation(req: PropagationUpdate) -> dict[str, Any]:
        clean: str | None = None
        if req.node_hash and req.node_hash.strip():
            try:
                clean, _ = parse_rns_address(req.node_hash)
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc
        lxmf_service.set_propagation_node(clean)
        await asyncio.to_thread(db.set_setting, "lxmf_propagation_node", clean or "")
        return {"propagation_node": clean}

    @app.get("/api/settings")
    async def get_settings() -> dict[str, Any]:
        config_text = ""
        config_path = ""
        if resolved_rns_dir:
            cfg = Path(resolved_rns_dir) / "config"
            config_path = str(cfg)
            if cfg.is_file():
                config_text = await asyncio.to_thread(cfg.read_text, encoding="utf-8")
        return {
            "lxmf_display_name": lxmf_service.display_name,
            "rns_config_path": config_path,
            "rns_config_text": config_text,
        }

    @app.post("/api/settings")
    async def update_settings(req: SettingsUpdate) -> dict[str, Any]:
        if req.lxmf_display_name is not None:
            clean_name = req.lxmf_display_name.strip() or "Lattice"
            lxmf_service.display_name = clean_name
            if lxmf_service.local_dest is not None:
                lxmf_service.local_dest.display_name = clean_name
            await asyncio.to_thread(db.set_setting, "lxmf_display_name", clean_name)

        restart_required = False
        if req.rns_config_text is not None and resolved_rns_dir:
            cfg = Path(resolved_rns_dir) / "config"
            cfg.parent.mkdir(parents=True, exist_ok=True)
            await asyncio.to_thread(cfg.write_text, req.rns_config_text, encoding="utf-8")
            restart_required = True

        return {
            "saved": True,
            "restart_required": restart_required,
            "lxmf_display_name": lxmf_service.display_name,
        }

    @app.websocket("/ws/messages")
    async def ws_messages(websocket: WebSocket) -> None:
        await message_ws_manager.connect(websocket)
        try:
            while True:
                await websocket.receive_text()
        except WebSocketDisconnect:
            pass
        finally:
            await message_ws_manager.disconnect(websocket)

    @app.websocket("/ws/announces")
    async def ws_announces(websocket: WebSocket) -> None:
        await ws_manager.connect(websocket)
        try:
            snapshot = await asyncio.to_thread(db.list_nodes, None, 200, 0)
            await websocket.send_json({"type": "snapshot", "nodes": snapshot})
            while True:
                # Just holding the socket open; if the client wants to talk, cool, we're ignoring it.
                await websocket.receive_text()
        except WebSocketDisconnect:
            pass
        finally:
            await ws_manager.disconnect(websocket)

    if resolved_web_dir.is_dir():
        app.mount("/static", StaticFiles(directory=str(resolved_web_dir)), name="static")

        @app.get("/", include_in_schema=False)
        async def index() -> FileResponse:
            return FileResponse(resolved_web_dir / "index.html")

    return app


app = create_app()

"""LXMF messaging service for sending/receiving Reticulum messages."""

from __future__ import annotations

import asyncio
import logging
import re
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Awaitable, Callable

from app.qr_util import decrypt_identity_backup, encrypt_identity_backup

logger = logging.getLogger(__name__)

_SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._-]+")

DEFAULT_SEND_TIMEOUT_SECONDS = 300.0


class LXMFService:
    """Manages persistent RNS identity, LXMF router, and inbound/outbound messages."""

    def __init__(
        self,
        storage_dir: str | Path,
        display_name: str = "Reticulum Client",
        send_timeout: float = DEFAULT_SEND_TIMEOUT_SECONDS,
        on_message: Callable[[dict[str, Any]], Awaitable[None]] | None = None,
        on_status: Callable[[int, str, str | None], Awaitable[None]] | None = None,
    ) -> None:
        self.storage_dir = Path(storage_dir)
        self.display_name = display_name
        self.send_timeout = send_timeout
        self._on_message = on_message
        self._on_status = on_status
        self._loop: asyncio.AbstractEventLoop | None = None
        self.identity: Any = None
        self.router: Any = None
        self.local_dest: Any = None
        self.propagation_node: str | None = None
        self.connected: bool = False
        self.error: str | None = None
        self._lock = threading.Lock()
        self._timers: dict[int, threading.Timer] = {}
        self._finished_ids: set[int] = set()

    @property
    def attachments_dir(self) -> Path:
        path = self.storage_dir / "attachments"
        path.mkdir(parents=True, exist_ok=True)
        return path

    @staticmethod
    def _sanitize_filename(name: str, fallback: str = "attachment.bin") -> str:
        clean = _SAFE_NAME_RE.sub("_", Path(name or fallback).name).strip("._")
        return clean or fallback

    def _save_attachment_bytes(self, kind: str, filename: str, raw: bytes) -> dict[str, Any]:
        safe = self._sanitize_filename(filename, f"{kind}.bin")
        stored_name = f"{uuid.uuid4().hex[:10]}_{safe}"
        dest = self.attachments_dir / stored_name
        dest.write_bytes(raw)
        return {
            "kind": kind,
            "name": safe,
            "stored_name": stored_name,
            "size": len(raw),
            "url": f"/api/lxmf/attachments/{stored_name}",
        }

    def _extract_inbound_attachments(self, message: Any) -> list[dict[str, Any]]:
        fields = getattr(message, "fields", None)
        if not isinstance(fields, dict):
            return []
        try:
            import LXMF  # type: ignore[import-not-found]
        except ImportError:
            return []

        saved: list[dict[str, Any]] = []
        img = fields.get(LXMF.FIELD_IMAGE)
        if isinstance(img, (list, tuple)) and len(img) >= 2 and isinstance(img[1], (bytes, bytearray)):
            ext = str(img[0] or "png").strip().lower() or "png"
            saved.append(self._save_attachment_bytes("image", f"image.{ext}", bytes(img[1])))

        aud = fields.get(LXMF.FIELD_AUDIO)
        if isinstance(aud, (list, tuple)) and len(aud) >= 2 and isinstance(aud[1], (bytes, bytearray)):
            ext = str(aud[0] or "opus").strip().lower() if isinstance(aud[0], str) else "opus"
            saved.append(self._save_attachment_bytes("audio", f"audio.{ext}", bytes(aud[1])))

        files = fields.get(LXMF.FIELD_FILE_ATTACHMENTS)
        if isinstance(files, (list, tuple)):
            for entry in files:
                if (
                    isinstance(entry, (list, tuple))
                    and len(entry) >= 2
                    and isinstance(entry[1], (bytes, bytearray))
                ):
                    saved.append(
                        self._save_attachment_bytes("file", str(entry[0] or "file.bin"), bytes(entry[1]))
                    )
        return saved

    @property
    def address(self) -> str:
        if self.local_dest is not None:
            return self.local_dest.hash.hex()
        return ""

    def prepare(self) -> bool:
        """Initialize identity and LXMRouter on the main thread (avoids signal errors in worker threads)."""
        try:
            import LXMF  # type: ignore[import-not-found]
            import RNS  # type: ignore[import-not-found]
        except ImportError as exc:
            self.connected = False
            self.error = f"LXMF/RNS not installed: {exc}"
            logger.warning(self.error)
            return False

        try:
            self.storage_dir.mkdir(parents=True, exist_ok=True)
            id_path = self.storage_dir / "identity"
            if id_path.is_file():
                self.identity = RNS.Identity.from_file(str(id_path))
            if self.identity is None:
                self.identity = RNS.Identity()
                self.identity.to_file(str(id_path))

            if self.router is None:
                self.router = LXMF.LXMRouter(
                    identity=self.identity,
                    storagepath=str(self.storage_dir),
                )
            if self.local_dest is None:
                self.local_dest = self.router.register_delivery_identity(
                    self.identity,
                    display_name=self.display_name,
                )
            return True
        except Exception as exc:
            self.connected = False
            self.error = f"Failed to initialize LXMF: {exc}"
            logger.exception(self.error)
            return False

    def start(self, loop: asyncio.AbstractEventLoop) -> bool:
        """Attach event loop and delivery callback to the LXMF router."""
        self._loop = loop
        if self.router is None or self.local_dest is None:
            if not self.prepare():
                return False

        try:
            self.router.register_delivery_callback(self._handle_inbound)
            self.connected = True
            self.error = None
            logger.info("LXMF initialized (address=%s)", self.address)
            return True
        except Exception as exc:
            self.connected = False
            self.error = f"Failed to start LXMF: {exc}"
            logger.exception(self.error)
            return False

    def stop(self) -> None:
        with self._lock:
            for timer in self._timers.values():
                timer.cancel()
            self._timers.clear()
        self.connected = False

    def status(self) -> dict[str, Any]:
        return {
            "connected": self.connected,
            "address": self.address,
            "display_name": self.display_name,
            "propagation_node": self.propagation_node,
            "send_timeout": self.send_timeout,
            "error": self.error,
        }

    def set_propagation_node(self, node_hash: str | None) -> None:
        """Configure optional LXMF outbound propagation node."""
        clean = node_hash.strip().lower() if node_hash and node_hash.strip() else None
        self.propagation_node = clean
        if self.connected and self.router is not None:
            try:
                self.router.set_outbound_propagation_node(
                    bytes.fromhex(clean) if clean else None
                )
            except Exception as exc:
                logger.warning("Failed setting propagation node %s: %s", clean, exc)

    def cancel_message(self, message_id: int) -> None:
        with self._lock:
            self._finished_ids.add(message_id)
            timer = self._timers.pop(message_id, None)
            if timer is not None:
                timer.cancel()

    def announce(self) -> bool:
        if not self.connected or self.local_dest is None:
            return False
        self.local_dest.announce()
        return True

    def _handle_inbound(self, message: Any) -> None:
        """Callback invoked by LXMRouter when an LXMF message arrives."""
        if self._loop is None or self._on_message is None or self._loop.is_closed():
            return

        src_hash = ""
        if getattr(message, "source_hash", None):
            src_hash = message.source_hash.hex()
        elif getattr(message, "source", None) and getattr(message.source, "hash", None):
            src_hash = message.source.hash.hex()

        title = ""
        raw_title = getattr(message, "title", None)
        if isinstance(raw_title, bytes):
            title = raw_title.decode("utf-8", errors="replace")
        elif raw_title:
            title = str(raw_title)

        content = ""
        raw_content = getattr(message, "content", None)
        if isinstance(raw_content, bytes):
            content = raw_content.decode("utf-8", errors="replace")
        elif raw_content:
            content = str(raw_content)

        msg_hash = message.hash.hex() if getattr(message, "hash", None) else None
        ts = float(getattr(message, "timestamp", None) or time.time())
        attachments = self._extract_inbound_attachments(message)

        event = {
            "peer_hash": src_hash,
            "direction": "in",
            "title": title,
            "content": content,
            "status": "received",
            "timestamp": ts,
            "message_hash": msg_hash,
            "attachments": attachments,
            "delivery_mode": "propagated" if getattr(message, "method", None) == 3 else "direct",
            "stamp_cost": int(getattr(message, "stamp_cost", 0) or 0),
        }
        asyncio.run_coroutine_threadsafe(self._on_message(event), self._loop)

    def _finish_outbound(self, message_id: int, status: str, msg_hash: str | None) -> None:
        with self._lock:
            if message_id in self._finished_ids:
                return
            self._finished_ids.add(message_id)
            timer = self._timers.pop(message_id, None)
            if timer is not None:
                timer.cancel()
        if self._loop and self._on_status and not self._loop.is_closed():
            asyncio.run_coroutine_threadsafe(
                self._on_status(message_id, status, msg_hash),
                self._loop,
            )

    def _send_sync(
        self,
        peer_hash: str,
        content: str,
        title: str,
        message_id: int,
        attachments: list[dict[str, Any]] | None = None,
        timeout: float = 30.0,
    ) -> dict[str, Any]:
        if not self.connected or self.router is None or self.local_dest is None:
            raise RuntimeError("LXMF is not connected.")

        import LXMF  # type: ignore[import-not-found]
        import RNS  # type: ignore[import-not-found]

        has_attachments = bool(attachments)
        if self.propagation_node:
            self.router.set_outbound_propagation_node(bytes.fromhex(self.propagation_node))
            desired_method = LXMF.LXMessage.PROPAGATED
            delivery_mode = "propagated"
        else:
            dest_bytes = bytes.fromhex(peer_hash)
            deadline = time.monotonic() + timeout
            if not RNS.Transport.has_path(dest_bytes):
                RNS.Transport.request_path(dest_bytes)
                while not RNS.Transport.has_path(dest_bytes):
                    if time.monotonic() >= deadline:
                        raise TimeoutError(f"Timed out waiting for path to {peer_hash}")
                    time.sleep(0.15)
            if not has_attachments and len(content.encode("utf-8")) <= 295:
                desired_method = LXMF.LXMessage.OPPORTUNISTIC
                delivery_mode = "opportunistic"
            else:
                desired_method = LXMF.LXMessage.DIRECT
                delivery_mode = "direct"

        dest_bytes = bytes.fromhex(peer_hash)
        peer_identity = RNS.Identity.recall(dest_bytes)
        if peer_identity is None:
            raise RuntimeError(f"Could not recall identity for {peer_hash}")

        peer_dest = RNS.Destination(
            peer_identity,
            RNS.Destination.OUT,
            RNS.Destination.SINGLE,
            "lxmf",
            "delivery",
        )

        fields: dict[int, Any] = {}
        file_list: list[list[Any]] = []
        for att in attachments or []:
            raw = att.get("bytes")
            if not isinstance(raw, (bytes, bytearray)):
                continue
            raw_bytes = bytes(raw)
            kind = att.get("kind", "file")
            fname = str(att.get("name") or "attachment.bin")
            if kind == "image" and LXMF.FIELD_IMAGE not in fields:
                ext = Path(fname).suffix.lstrip(".").lower() or "png"
                fields[LXMF.FIELD_IMAGE] = [ext, raw_bytes]
            elif kind == "audio" and LXMF.FIELD_AUDIO not in fields:
                ext = Path(fname).suffix.lstrip(".").lower() or "opus"
                fields[LXMF.FIELD_AUDIO] = [ext, raw_bytes]
            else:
                file_list.append([fname, raw_bytes])
        if file_list:
            fields[LXMF.FIELD_FILE_ATTACHMENTS] = file_list

        lxm = LXMF.LXMessage(
            peer_dest,
            self.local_dest,
            content,
            title=title,
            fields=fields or None,
            desired_method=desired_method,
        )

        msg_hash = lxm.hash.hex() if getattr(lxm, "hash", None) else None
        stamp_cost = 0
        try:
            cost = self.router.get_outbound_stamp_cost(dest_bytes)
            if cost:
                stamp_cost = int(cost)
        except Exception:
            pass

        def on_delivery(_: Any) -> None:
            self._finish_outbound(message_id, "delivered", msg_hash)

        def on_failed(_: Any) -> None:
            self._finish_outbound(message_id, "failed", msg_hash)

        def on_timeout() -> None:
            self._finish_outbound(message_id, "timeout", msg_hash)

        with self._lock:
            self._finished_ids.discard(message_id)
            timer = threading.Timer(self.send_timeout, on_timeout)
            timer.daemon = True
            self._timers[message_id] = timer
            timer.start()

        lxm.register_delivery_callback(on_delivery)
        lxm.register_failed_callback(on_failed)
        self.router.handle_outbound(lxm)
        return {
            "message_hash": msg_hash,
            "delivery_mode": delivery_mode,
            "stamp_cost": stamp_cost,
        }

    async def send_message(
        self,
        peer_hash: str,
        content: str,
        title: str = "",
        message_id: int = 0,
        attachments: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        return await asyncio.to_thread(
            self._send_sync,
            peer_hash,
            content,
            title,
            message_id,
            attachments,
        )

    def sync_propagation_node(self) -> dict[str, Any]:
        """Trigger a manual message sync from the configured outbound propagation node."""
        if not self.connected or self.router is None or self.identity is None:
            raise RuntimeError("LXMF is not connected.")
        if not self.propagation_node:
            raise ValueError("No propagation node is configured.")
        self.router.set_outbound_propagation_node(bytes.fromhex(self.propagation_node))
        self.router.request_messages_from_propagation_node(self.identity)
        return {"synced": True, "propagation_node": self.propagation_node}

    def get_stamp_cost(self, peer_hash: str) -> dict[str, Any]:
        """Return known outbound stamp cost and propagation stamp cost for a peer."""
        if not self.connected or self.router is None:
            return {"peer_hash": peer_hash, "stamp_cost": 0, "propagation_cost": 0}
        dest_bytes = bytes.fromhex(peer_hash)
        cost = 0
        prop_cost = 0
        try:
            c = self.router.get_outbound_stamp_cost(dest_bytes)
            cost = int(c) if c else 0
        except Exception:
            pass
        try:
            if self.propagation_node:
                pc = self.router.get_outbound_propagation_cost(bytes.fromhex(self.propagation_node))
                prop_cost = int(pc) if pc else 0
        except Exception:
            pass
        return {"peer_hash": peer_hash, "stamp_cost": cost, "propagation_cost": prop_cost}

    def export_identity(self, passphrase: str) -> str:
        """Export the local RNS.Identity encrypted with a passphrase."""
        id_path = self.storage_dir / "identity"
        if self.identity is not None:
            raw = self.identity.get_private_key()
        elif id_path.is_file():
            raw = id_path.read_bytes()
        else:
            raise RuntimeError("No LXMF identity exists yet.")
        return encrypt_identity_backup(raw, passphrase, self.address)

    def import_identity(self, backup_text: str, passphrase: str) -> dict[str, Any]:
        """Decrypt and restore an RNS.Identity backup into storage_dir/identity."""
        import RNS  # type: ignore[import-not-found]

        raw = decrypt_identity_backup(backup_text, passphrase)
        ident = RNS.Identity.from_bytes(raw)
        if ident is None:
            raise ValueError("Decrypted data is not a valid Reticulum identity.")
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        ident.to_file(str(self.storage_dir / "identity"))
        return {
            "imported": True,
            "address": ident.hexhash,
            "restart_required": True,
        }

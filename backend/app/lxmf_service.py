"""LXMF messaging service for sending/receiving Reticulum messages."""

from __future__ import annotations

import asyncio
import logging
import threading
import time
from pathlib import Path
from typing import Any, Awaitable, Callable

logger = logging.getLogger(__name__)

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

        event = {
            "peer_hash": src_hash,
            "direction": "in",
            "title": title,
            "content": content,
            "status": "received",
            "timestamp": ts,
            "message_hash": msg_hash,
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
        timeout: float = 30.0,
    ) -> str | None:
        if not self.connected or self.router is None or self.local_dest is None:
            raise RuntimeError("LXMF is not connected.")

        import LXMF  # type: ignore[import-not-found]
        import RNS  # type: ignore[import-not-found]

        if self.propagation_node:
            self.router.set_outbound_propagation_node(bytes.fromhex(self.propagation_node))
            desired_method = LXMF.LXMessage.PROPAGATED
        else:
            dest_bytes = bytes.fromhex(peer_hash)
            deadline = time.monotonic() + timeout
            if not RNS.Transport.has_path(dest_bytes):
                RNS.Transport.request_path(dest_bytes)
                while not RNS.Transport.has_path(dest_bytes):
                    if time.monotonic() >= deadline:
                        raise TimeoutError(f"Timed out waiting for path to {peer_hash}")
                    time.sleep(0.15)
            desired_method = (
                LXMF.LXMessage.OPPORTUNISTIC
                if len(content.encode("utf-8")) <= 295
                else LXMF.LXMessage.DIRECT
            )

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

        lxm = LXMF.LXMessage(
            peer_dest,
            self.local_dest,
            content,
            title=title,
            desired_method=desired_method,
        )

        msg_hash = lxm.hash.hex() if getattr(lxm, "hash", None) else None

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
        return msg_hash

    async def send_message(
        self,
        peer_hash: str,
        content: str,
        title: str = "",
        message_id: int = 0,
    ) -> str | None:
        return await asyncio.to_thread(
            self._send_sync,
            peer_hash,
            content,
            title,
            message_id,
        )

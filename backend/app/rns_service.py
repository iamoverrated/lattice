"""Reticulum (RNS) initialization and announce handler service."""

from __future__ import annotations

import asyncio
import logging
import re
import threading
import time
from pathlib import Path
from typing import Any, Awaitable, Callable

from app.rns_config import diagnose_rns_error, resolve_rns_config_path

logger = logging.getLogger(__name__)

_HEX_HASH_RE = re.compile(r"^[0-9a-fA-F]{32}$")


def parse_rns_address(address: str) -> tuple[str, str]:
    """Split a NomadNet address into (destination_hash, page_path)."""
    raw = address.strip()
    if not raw:
        raise ValueError("Address cannot be empty.")

    if ":/" in raw:
        dest, path = raw.split(":/", 1)
        path = "/" + path.lstrip("/")
    elif ":" in raw:
        dest, path = raw.split(":", 1)
        path = ("/" + path.lstrip("/")) if path.strip() else "/page/index.mu"
    elif "/" in raw:
        dest, path = raw.split("/", 1)
        path = "/" + path.lstrip("/")
    else:
        dest = raw
        path = "/page/index.mu"

    dest = dest.strip().lower()
    if not _HEX_HASH_RE.match(dest):
        raise ValueError(f"Invalid RNS destination hash: {dest!r}")

    if path == "/":
        path = "/page/index.mu"

    return dest, path


def _unpack_msgpack_display_name(app_data: bytes) -> str | None:
    """Extract display name from msgpack-encoded LXMF announce app_data."""
    if not app_data:
        return None
    first = app_data[0]
    # LXMF 0.5+ packs announce app_data as msgpack instead of plain UTF-8,
    # because why make anything easy.
    if not (0x90 <= first <= 0x9F or first in (0xDC, 0xDD)):
        return None

    try:
        from RNS.vendor import umsgpack  # type: ignore[import-not-found]

        unpacked = umsgpack.unpackb(app_data)
        if isinstance(unpacked, (list, tuple)) and len(unpacked) > 0:
            name = unpacked[0]
            if isinstance(name, bytes):
                return name.decode("utf-8", errors="replace").replace("\x00", "").strip()
            if isinstance(name, str):
                return name.replace("\x00", "").strip()
            return ""
    except Exception:
        pass

    # Some peers send truncated or slightly cursed msgpack frames; salvage what we can.
    if 0x91 <= first <= 0x9F and len(app_data) >= 3 and app_data[1] in (0xC4, 0xD9):
        length = app_data[2]
        raw = app_data[3 : 3 + length]
        return raw.decode("utf-8", errors="replace").replace("\x00", "").strip()
    if 0x91 <= first <= 0x9F and len(app_data) >= 2 and 0xA0 <= app_data[1] <= 0xBF:
        length = app_data[1] & 0x1F
        raw = app_data[2 : 2 + length]
        return raw.decode("utf-8", errors="replace").replace("\x00", "").strip()
    return None


def decode_app_data(app_data: bytes | None) -> str:
    """Decode NomadNet (UTF-8) or LXMF (msgpack/UTF-8) announce app_data into a display name."""
    if not app_data:
        return ""
    if isinstance(app_data, str):
        return app_data.replace("\x00", "").strip()

    msgpack_name = _unpack_msgpack_display_name(app_data)
    if msgpack_name is not None:
        return msgpack_name

    try:
        text = app_data.decode("utf-8", errors="replace")
    except Exception:
        return ""
    return text.replace("\x00", "").strip()


class NomadNetAnnounceHandler:
    """RNS announce handler filtered to a specific aspect (default: nomadnetwork.node)."""

    def __init__(
        self,
        aspect_filter: str = "nomadnetwork.node",
        on_announce: Callable[[dict[str, Any]], None] | None = None,
        hops_resolver: Callable[[bytes], int] | None = None,
    ) -> None:
        self.aspect_filter = aspect_filter
        self._on_announce = on_announce
        self._hops_resolver = hops_resolver

    def received_announce(
        self,
        destination_hash: bytes,
        announced_identity: Any,
        app_data: bytes | None,
    ) -> None:
        """Invoked by RNS.Transport when a matching announce arrives."""
        dest_hex = (
            destination_hash.hex()
            if isinstance(destination_hash, (bytes, bytearray))
            else str(destination_hash)
        ).lower()

        display_name = decode_app_data(app_data)
        hops = 0
        if self._hops_resolver is not None:
            try:
                resolved = int(self._hops_resolver(destination_hash))
                hops = resolved if 0 <= resolved < 128 else 0
            except Exception:
                hops = 0

        raw_app_data = (
            app_data.hex()
            if isinstance(app_data, (bytes, bytearray)) and len(app_data) > 0
            else None
        )

        event = {
            "destination_hash": dest_hex,
            "display_name": display_name,
            "hops": hops,
            "last_seen": time.time(),
            "aspect": self.aspect_filter,
            "raw_app_data": raw_app_data,
        }

        if self._on_announce is not None:
            self._on_announce(event)


class RNSService:
    """Manages the Reticulum instance and bridges RNS announces into asyncio."""

    def __init__(
        self,
        config_dir: str | None = None,
        aspect_filter: str = "nomadnetwork.node",
        on_announce_coro: Callable[[dict[str, Any]], Awaitable[None]] | None = None,
    ) -> None:
        self.config_dir = config_dir
        self.aspect_filter = aspect_filter
        self._on_announce_coro = on_announce_coro
        self._loop: asyncio.AbstractEventLoop | None = None
        self.reticulum: Any = None
        self.identity: Any = None
        self.handler: NomadNetAnnounceHandler | None = None
        self.lxmf_handler: NomadNetAnnounceHandler | None = None
        self.prop_handler: NomadNetAnnounceHandler | None = None
        self.connected: bool = False
        self.error: str | None = None
        self._links: dict[str, Any] = {}
        self._links_lock = threading.Lock()

    def _dispatch_announce(self, event: dict[str, Any]) -> None:
        """Thread-safe bridge from RNS callback thread to the asyncio event loop."""
        if self._loop is None or self._on_announce_coro is None:
            return
        if self._loop.is_closed():
            return
        asyncio.run_coroutine_threadsafe(self._on_announce_coro(event), self._loop)

    def start(self, loop: asyncio.AbstractEventLoop) -> bool:
        """Initialize RNS and register the NomadNet announce handler."""
        self._loop = loop
        try:
            import RNS  # type: ignore[import-not-found]
        except ImportError as exc:
            self.connected = False
            self.error = f"RNS library not installed: {exc}"
            logger.warning(self.error)
            return False

        try:
            self.reticulum = (
                RNS.Reticulum.get_instance()
                or RNS.Reticulum(configdir=self.config_dir)
            )
            if self.identity is None and self.config_dir:
                id_path = Path(self.config_dir) / "client_identity"
                if id_path.is_file():
                    self.identity = RNS.Identity.from_file(str(id_path))
                if self.identity is None:
                    id_path.parent.mkdir(parents=True, exist_ok=True)
                    self.identity = RNS.Identity()
                    self.identity.to_file(str(id_path))
            self.handler = NomadNetAnnounceHandler(
                aspect_filter=self.aspect_filter,
                on_announce=self._dispatch_announce,
                hops_resolver=RNS.Transport.hops_to,
            )
            RNS.Transport.register_announce_handler(self.handler)
            self.lxmf_handler = NomadNetAnnounceHandler(
                aspect_filter="lxmf.delivery",
                on_announce=self._dispatch_announce,
                hops_resolver=RNS.Transport.hops_to,
            )
            RNS.Transport.register_announce_handler(self.lxmf_handler)
            self.prop_handler = NomadNetAnnounceHandler(
                aspect_filter="lxmf.propagation",
                on_announce=self._dispatch_announce,
                hops_resolver=RNS.Transport.hops_to,
            )
            RNS.Transport.register_announce_handler(self.prop_handler)
            self.connected = True
            self.error = None
            logger.info(
                "RNS initialized (config_dir=%s, aspect_filter=%s)",
                self.config_dir,
                self.aspect_filter,
            )
            return True
        except Exception as exc:
            self.connected = False
            self.error = f"Failed to initialize RNS: {exc}"
            logger.exception(self.error)
            return False

    def stop(self) -> None:
        """Close cached links and mark the service stopped."""
        with self._links_lock:
            for link in self._links.values():
                try:
                    link.teardown()
                except Exception:
                    pass
            self._links.clear()
        self.connected = False

    def _drop_link(self, destination_hash: str, link: Any | None = None) -> None:
        with self._links_lock:
            existing = self._links.get(destination_hash)
            if existing is not None and (link is None or existing is link):
                self._links.pop(destination_hash, None)
                try:
                    existing.teardown()
                except Exception:
                    pass

    def _get_or_open_link(
        self,
        destination_hash: str,
        deadline: float,
        cancel_event: threading.Event | None = None,
    ) -> Any:
        import RNS  # type: ignore[import-not-found]

        with self._links_lock:
            cached = self._links.get(destination_hash)
            if cached is not None and cached.status == RNS.Link.ACTIVE:
                return cached
            if cached is not None:
                self._links.pop(destination_hash, None)

        dest_bytes = bytes.fromhex(destination_hash)
        if not RNS.Transport.has_path(dest_bytes):
            RNS.Transport.request_path(dest_bytes)
            while not RNS.Transport.has_path(dest_bytes):
                if cancel_event and cancel_event.is_set():
                    raise InterruptedError("Cancelled")
                if time.monotonic() >= deadline:
                    raise TimeoutError(f"Timed out waiting for path to {destination_hash}")
                time.sleep(0.15)

        identity = RNS.Identity.recall(dest_bytes)
        if identity is None:
            raise RuntimeError(f"Could not recall identity for {destination_hash}")

        destination = RNS.Destination(
            identity,
            RNS.Destination.OUT,
            RNS.Destination.SINGLE,
            "nomadnetwork",
            "node",
        )
        link = RNS.Link(destination)
        while link.status != RNS.Link.ACTIVE:
            if cancel_event and cancel_event.is_set():
                try:
                    link.teardown()
                except Exception:
                    pass
                raise InterruptedError("Cancelled")
            if link.status == RNS.Link.CLOSED:
                raise ConnectionError(f"Link closed while connecting to {destination_hash}")
            if time.monotonic() >= deadline:
                try:
                    link.teardown()
                except Exception:
                    pass
                raise TimeoutError(f"Timed out establishing link to {destination_hash}")
            time.sleep(0.1)

        with self._links_lock:
            self._links[destination_hash] = link
        if self.identity is not None:
            try:
                link.identify(self.identity)
            except Exception as exc:
                logger.warning("link.identify failed for %s: %s", destination_hash, exc)
        return link

    def status(self) -> dict[str, Any]:
        """Return current RNS connection status."""
        return {
            "connected": self.connected,
            "aspect_filter": self.aspect_filter,
            "config_dir": self.config_dir,
            "error": self.error,
        }

    def _fetch_page_sync(
        self,
        destination_hash: str,
        path: str = "/page/index.mu",
        data: dict[str, Any] | None = None,
        timeout: float = 30.0,
    ) -> str:
        """Blocking RNS page fetch executed in a worker thread."""
        if not self.connected:
            raise RuntimeError("RNS is not connected.")

        deadline = time.monotonic() + timeout
        link = self._get_or_open_link(destination_hash, deadline)

        done = threading.Event()
        result_box: dict[str, Any] = {}

        def on_response(receipt: Any) -> None:
            # RNS closes Resource file handles the microsecond this callback returns,
            # so slurp it now or enjoy an "I/O operation on closed file" surprise.
            resp = receipt.response
            if hasattr(resp, "read"):
                try:
                    resp = resp.read()
                except Exception as exc:
                    result_box["error"] = f"Failed reading response stream: {exc}"
                    done.set()
                    return
            result_box["response"] = resp
            done.set()

        def on_failed(receipt: Any) -> None:
            result_box["error"] = f"Request failed for {destination_hash}{path}"
            done.set()

        link.request(
            path,
            data=data,
            response_callback=on_response,
            failed_callback=on_failed,
        )

        remaining = max(0.5, deadline - time.monotonic())
        if not done.wait(timeout=remaining):
            self._drop_link(destination_hash, link)
            raise TimeoutError(f"Timed out waiting for response from {destination_hash}{path}")

        if "error" in result_box:
            self._drop_link(destination_hash, link)
            raise RuntimeError(result_box["error"])

        payload = result_box.get("response")
        if payload is None:
            return ""
        if isinstance(payload, bytes):
            return payload.decode("utf-8", errors="replace")
        return str(payload)

    async def fetch_page(
        self,
        destination_hash: str,
        path: str = "/page/index.mu",
        data: dict[str, Any] | None = None,
        timeout: float = 30.0,
    ) -> str:
        """Fetch a Micron (.mu) page from a NomadNet node over RNS."""
        return await asyncio.to_thread(
            self._fetch_page_sync,
            destination_hash,
            path,
            data,
            timeout,
        )

    def _download_file_sync(
        self,
        destination_hash: str,
        remote_path: str,
        dest_file: Path,
        on_progress: Callable[[float, int, int], None] | None = None,
        cancel_event: threading.Event | None = None,
        timeout: float = 300.0,
    ) -> int:
        """Download a remote file over RNS Resource API and write it to dest_file."""
        if not self.connected:
            raise RuntimeError("RNS is not connected.")

        import RNS  # type: ignore[import-not-found]

        dest_bytes = bytes.fromhex(destination_hash)
        deadline = time.monotonic() + timeout

        if not RNS.Transport.has_path(dest_bytes):
            RNS.Transport.request_path(dest_bytes)
            while not RNS.Transport.has_path(dest_bytes):
                if cancel_event and cancel_event.is_set():
                    raise InterruptedError("Download cancelled")
                if time.monotonic() >= deadline:
                    raise TimeoutError(f"Timed out waiting for path to {destination_hash}")
                time.sleep(0.15)

        identity = RNS.Identity.recall(dest_bytes)
        if identity is None:
            raise RuntimeError(f"Could not recall identity for {destination_hash}")

        destination = RNS.Destination(
            identity,
            RNS.Destination.OUT,
            RNS.Destination.SINGLE,
            "nomadnetwork",
            "node",
        )

        link = RNS.Link(destination)
        try:
            while link.status != RNS.Link.ACTIVE:
                if cancel_event and cancel_event.is_set():
                    raise InterruptedError("Download cancelled")
                if link.status == RNS.Link.CLOSED:
                    raise ConnectionError(f"Link closed while connecting to {destination_hash}")
                if time.monotonic() >= deadline:
                    raise TimeoutError(f"Timed out establishing link to {destination_hash}")
                time.sleep(0.1)

            if self.identity is not None:
                try:
                    link.identify(self.identity)
                except Exception as exc:
                    logger.warning("link.identify failed for %s: %s", destination_hash, exc)

            done = threading.Event()
            result_box: dict[str, Any] = {}

            def on_response(receipt: Any) -> None:
                resp = receipt.response
                if hasattr(resp, "read"):
                    try:
                        resp = resp.read()
                    except Exception as exc:
                        result_box["error"] = f"Failed reading response stream: {exc}"
                        done.set()
                        return
                result_box["response"] = resp
                done.set()

            def on_failed(receipt: Any) -> None:
                result_box["error"] = f"File request failed for {destination_hash}{remote_path}"
                done.set()

            def on_progress_cb(receipt: Any) -> None:
                if on_progress is None:
                    return
                prog = float(getattr(receipt, "progress", 0.0) or 0.0)
                total_sz = int(getattr(receipt, "response_size", 0) or 0)
                recv_sz = int(total_sz * prog) if total_sz > 0 else 0
                on_progress(min(max(prog, 0.0), 1.0), recv_sz, total_sz)

            link.request(
                remote_path,
                data=None,
                response_callback=on_response,
                failed_callback=on_failed,
                progress_callback=on_progress_cb,
            )

            while not done.wait(timeout=0.25):
                if cancel_event and cancel_event.is_set():
                    raise InterruptedError("Download cancelled")
                if time.monotonic() >= deadline:
                    raise TimeoutError(
                        f"Timed out downloading {destination_hash}{remote_path}"
                    )

            if "error" in result_box:
                raise RuntimeError(result_box["error"])

            payload = result_box.get("response")
            if payload is None:
                raw_bytes = b""
            elif isinstance(payload, bytes):
                raw_bytes = payload
            elif isinstance(payload, str):
                raw_bytes = payload.encode("utf-8")
            else:
                raw_bytes = bytes(payload)

            dest_file.parent.mkdir(parents=True, exist_ok=True)
            tmp_file = dest_file.with_suffix(dest_file.suffix + ".part")
            tmp_file.write_bytes(raw_bytes)
            tmp_file.replace(dest_file)

            size = len(raw_bytes)
            if on_progress is not None:
                on_progress(1.0, size, size)
            return size
        finally:
            try:
                link.teardown()
            except Exception:
                pass

    async def download_file(
        self,
        destination_hash: str,
        remote_path: str,
        dest_file: Path,
        on_progress: Callable[[float, int, int], None] | None = None,
        cancel_event: threading.Event | None = None,
        timeout: float = 300.0,
    ) -> int:
        """Download a file from a NomadNet node over RNS."""
        return await asyncio.to_thread(
            self._download_file_sync,
            destination_hash,
            remote_path,
            dest_file,
            on_progress,
            cancel_event,
            timeout,
        )

    def get_diagnostics(
        self, node_lookup: dict[str, dict[str, Any]] | None = None
    ) -> dict[str, Any]:
        """Collect live Reticulum interface traffic, rnsd mode, links, and path table."""
        config_path = str(resolve_rns_config_path(self.config_dir))
        shared_instance = False
        transport_enabled = False
        interfaces: list[dict[str, Any]] = []
        paths: list[dict[str, Any]] = []
        links: list[dict[str, Any]] = []
        local_clients = 0

        if self.connected:
            try:
                import RNS  # type: ignore[import-not-found]

                shared_instance = bool(
                    getattr(self.reticulum, "is_connected_to_shared_instance", False)
                    or getattr(RNS.Transport, "interface_to_shared_instance", None)
                    is not None
                )
                transport_enabled = bool(RNS.Reticulum.transport_enabled())
                local_clients = len(
                    getattr(RNS.Transport, "local_client_interfaces", []) or []
                )

                for iface in list(getattr(RNS.Transport, "interfaces", []) or []):
                    rxb = int(getattr(iface, "rxb", 0) or 0)
                    txb = int(getattr(iface, "txb", 0) or 0)
                    bitrate = int(getattr(iface, "bitrate", 0) or 0)
                    interfaces.append({
                        "name": str(getattr(iface, "name", "Interface")),
                        "type": type(iface).__name__,
                        "online": bool(getattr(iface, "online", False)),
                        "rxb": rxb,
                        "txb": txb,
                        "bitrate": bitrate,
                        "mode": str(getattr(iface, "mode", "")),
                    })

                known = node_lookup or {}
                raw_table = dict(getattr(RNS.Transport, "path_table", {}) or {})
                for dest_bytes, entry in raw_table.items():
                    dest_hex = (
                        dest_bytes.hex()
                        if isinstance(dest_bytes, (bytes, bytearray))
                        else str(dest_bytes)
                    ).lower()
                    hops = 0
                    next_hop = ""
                    iface_name = ""
                    expires = 0.0
                    if isinstance(entry, (list, tuple)):
                        if len(entry) > 1 and isinstance(entry[1], (bytes, bytearray)):
                            next_hop = entry[1].hex()
                        if len(entry) > 2:
                            hops = int(entry[2] or 0)
                        if len(entry) > 3:
                            expires = float(entry[3] or 0.0)
                        if len(entry) > 5 and entry[5] is not None:
                            iface_name = str(getattr(entry[5], "name", entry[5]))

                    node_info = known.get(dest_hex, {})
                    paths.append({
                        "destination_hash": dest_hex,
                        "display_name": node_info.get("display_name") or "",
                        "aspect": node_info.get("aspect") or "",
                        "hops": hops,
                        "is_direct": hops <= 1,
                        "interface": iface_name,
                        "next_hop": next_hop,
                        "expires": expires,
                    })
                paths.sort(key=lambda p: (p["hops"], p["destination_hash"]))

                with self._links_lock:
                    for dest_hex, link in self._links.items():
                        rtt = getattr(link, "rtt", None)
                        links.append({
                            "destination_hash": dest_hex,
                            "status": str(getattr(link, "status", "")),
                            "rtt_ms": round(float(rtt) * 1000.0, 1) if rtt else None,
                        })
            except Exception as exc:
                logger.debug("Diagnostics collection error: %s", exc)

        mode = "shared_rnsd" if shared_instance else ("standalone" if self.connected else "offline")
        return {
            "connected": self.connected,
            "mode": mode,
            "shared_instance": shared_instance,
            "transport_enabled": transport_enabled,
            "local_clients": local_clients,
            "config_path": config_path,
            "error": self.error,
            "diagnostic_hint": diagnose_rns_error(self.error, shared_instance, self.connected),
            "interfaces": interfaces,
            "paths": paths,
            "links": links,
        }

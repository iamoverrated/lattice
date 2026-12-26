"""Background download queue manager for Reticulum Resource transfers."""

from __future__ import annotations

import asyncio
import logging
import mimetypes
import re
import threading
import time
from pathlib import Path
from typing import Any, Awaitable, Callable

from app.db import Database
from app.rns_service import RNSService

logger = logging.getLogger(__name__)

_SAFE_NAME_RE = re.compile(r"[^a-zA-Z0-9._-]+")


def safe_filename(remote_path: str) -> str:
    """Extract a sanitized filename from a remote NomadNet path."""
    raw_name = Path(remote_path.rstrip("/")).name or "download.bin"
    cleaned = _SAFE_NAME_RE.sub("_", raw_name).strip("._")
    return cleaned or "download.bin"


class DownloadManager:
    """Manages queued RNS file downloads, progress updates, and cancellation."""

    def __init__(
        self,
        db: Database,
        rns_service: RNSService,
        downloads_dir: str | Path,
        on_update: Callable[[dict[str, Any]], Awaitable[None]] | None = None,
    ) -> None:
        self.db = db
        self.rns_service = rns_service
        self.downloads_dir = Path(downloads_dir)
        self._on_update = on_update
        self._queue: asyncio.Queue[int] = asyncio.Queue()
        self._cancel_events: dict[int, threading.Event] = {}
        self._cancelled_queued: set[int] = set()
        self._worker_task: asyncio.Task[None] | None = None
        self._loop: asyncio.AbstractEventLoop | None = None

    def start(self, loop: asyncio.AbstractEventLoop) -> None:
        self.downloads_dir.mkdir(parents=True, exist_ok=True)
        self._loop = loop
        if self._worker_task is None or self._worker_task.done():
            self._worker_task = loop.create_task(self._worker_loop())

    async def stop(self) -> None:
        for ev in self._cancel_events.values():
            ev.set()
        if self._worker_task is not None and not self._worker_task.done():
            self._worker_task.cancel()
            try:
                await self._worker_task
            except asyncio.CancelledError:
                pass
        self._worker_task = None

    async def _emit(self, record: dict[str, Any] | None) -> None:
        if record is not None and self._on_update is not None:
            await self._on_update(record)

    async def enqueue(self, destination_hash: str, remote_path: str) -> dict[str, Any]:
        filename = safe_filename(remote_path)
        mime_type, _ = mimetypes.guess_type(filename)
        if not mime_type:
            if filename.endswith(".mu"):
                mime_type = "text/plain"
            else:
                mime_type = "application/octet-stream"

        record = await asyncio.to_thread(
            self.db.create_download,
            destination_hash,
            remote_path,
            filename,
            mime_type,
            time.time(),
        )
        await self._emit(record)
        await self._queue.put(int(record["id"]))
        return record

    async def cancel(self, download_id: int) -> dict[str, Any] | None:
        record = await asyncio.to_thread(self.db.get_download, download_id)
        if record is None:
            return None

        if record["status"] in ("completed", "failed", "cancelled"):
            return record

        ev = self._cancel_events.get(download_id)
        if ev is not None:
            ev.set()
        else:
            self._cancelled_queued.add(download_id)

        updated = await asyncio.to_thread(
            self.db.update_download,
            download_id,
            status="cancelled",
            updated_at=time.time(),
        )
        await self._emit(updated)
        return updated

    async def delete(self, download_id: int) -> bool:
        """Cancel if active, remove local file, and delete DB record."""
        record = await asyncio.to_thread(self.db.get_download, download_id)
        if record is None:
            return False

        if record["status"] in ("queued", "downloading"):
            await self.cancel(download_id)

        local_path = record.get("local_path")
        if local_path:
            try:
                Path(local_path).unlink(missing_ok=True)
            except Exception:
                pass

        return await asyncio.to_thread(self.db.delete_download, download_id)

    async def _worker_loop(self) -> None:
        while True:
            download_id = await self._queue.get()
            try:
                if download_id in self._cancelled_queued:
                    self._cancelled_queued.discard(download_id)
                    continue

                record = await asyncio.to_thread(self.db.get_download, download_id)
                if record is None or record["status"] == "cancelled":
                    continue

                await self._process_download(record)
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("Unhandled error in download worker for id=%s", download_id)
            finally:
                self._queue.task_done()

    async def _process_download(self, record: dict[str, Any]) -> None:
        download_id = int(record["id"])
        dest_file = self.downloads_dir / f"{download_id}_{record['filename']}"
        cancel_ev = threading.Event()
        self._cancel_events[download_id] = cancel_ev

        started = await asyncio.to_thread(
            self.db.update_download,
            download_id,
            status="downloading",
            progress=0.0,
            local_path=str(dest_file),
            updated_at=time.time(),
        )
        await self._emit(started)

        last_emit = [0.0, -1.0]

        def on_progress(progress: float, received_bytes: int, total_bytes: int) -> None:
            now = time.monotonic()
            if (
                progress < 1.0
                and (now - last_emit[0]) < 0.25
                and abs(progress - last_emit[1]) < 0.02
            ):
                return
            last_emit[0] = now
            last_emit[1] = progress
            if self._loop and not self._loop.is_closed():
                asyncio.run_coroutine_threadsafe(
                    self._update_progress(download_id, progress, received_bytes, total_bytes),
                    self._loop,
                )

        try:
            size_bytes = await self.rns_service.download_file(
                destination_hash=record["destination_hash"],
                remote_path=record["remote_path"],
                dest_file=dest_file,
                on_progress=on_progress,
                cancel_event=cancel_ev,
            )
            now = time.time()
            completed = await asyncio.to_thread(
                self.db.update_download,
                download_id,
                status="completed",
                progress=1.0,
                received_bytes=size_bytes,
                size_bytes=size_bytes,
                local_path=str(dest_file),
                updated_at=now,
                completed_at=now,
            )
            await self._emit(completed)
        except InterruptedError:
            cancelled = await asyncio.to_thread(
                self.db.update_download,
                download_id,
                status="cancelled",
                updated_at=time.time(),
            )
            await self._emit(cancelled)
        except Exception as exc:
            failed = await asyncio.to_thread(
                self.db.update_download,
                download_id,
                status="failed",
                error=str(exc),
                updated_at=time.time(),
            )
            await self._emit(failed)
        finally:
            self._cancel_events.pop(download_id, None)

    async def _update_progress(
        self,
        download_id: int,
        progress: float,
        received_bytes: int,
        total_bytes: int,
    ) -> None:
        current = await asyncio.to_thread(self.db.get_download, download_id)
        if current is None or current["status"] != "downloading":
            return
        updated = await asyncio.to_thread(
            self.db.update_download,
            download_id,
            progress=progress,
            received_bytes=received_bytes,
            size_bytes=total_bytes if total_bytes > 0 else None,
            updated_at=time.time(),
        )
        await self._emit(updated)

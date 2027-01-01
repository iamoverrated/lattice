"""Built-in personal NomadNet node hosting service for Lattice."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

_STARTER_INDEX_MU = """`!Lattice Personal NomadNet Node`!

Welcome to this personal Reticulum / NomadNet node hosted directly from Lattice.

- `[/page/index.mu`Home]
"""


class NodeHostService:
    """Serves a local directory of .mu pages and files as a nomadnetwork.node destination."""

    def __init__(
        self,
        storage_dir: str | Path,
        pages_dir: str | Path | None = None,
        files_dir: str | Path | None = None,
        node_name: str = "Lattice Node",
    ) -> None:
        self.storage_dir = Path(storage_dir)
        base_host = self.storage_dir / "hosted_node"
        self.pages_dir = Path(pages_dir) if pages_dir else (base_host / "pages")
        self.files_dir = Path(files_dir) if files_dir else (base_host / "files")
        self.node_name = node_name.strip() or "Lattice Node"
        self.enabled: bool = False
        self.running: bool = False
        self.error: str | None = None
        self.identity: Any = None
        self.destination: Any = None
        self._registered_paths: list[str] = []
        self._page_count: int = 0
        self._file_count: int = 0

    @property
    def destination_hash(self) -> str:
        if self.destination is not None:
            return self.destination.hash.hex()
        return ""

    def ensure_dirs(self) -> None:
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self.pages_dir.mkdir(parents=True, exist_ok=True)
        self.files_dir.mkdir(parents=True, exist_ok=True)
        index_file = self.pages_dir / "index.mu"
        if not index_file.is_file():
            index_file.write_text(_STARTER_INDEX_MU, encoding="utf-8")

    def configure(
        self,
        enabled: bool,
        node_name: str | None = None,
        pages_dir: str | None = None,
        files_dir: str | None = None,
    ) -> None:
        self.enabled = bool(enabled)
        if node_name is not None:
            self.node_name = node_name.strip() or "Lattice Node"
        if pages_dir is not None and pages_dir.strip():
            self.pages_dir = Path(pages_dir.strip())
        if files_dir is not None and files_dir.strip():
            self.files_dir = Path(files_dir.strip())

    def start(self) -> bool:
        """Initialize the nomadnetwork.node destination and register page/file handlers."""
        self.ensure_dirs()
        if not self.enabled:
            self.stop()
            return False

        try:
            import RNS  # type: ignore[import-not-found]
        except ImportError as exc:
            self.running = False
            self.error = f"RNS not installed: {exc}"
            return False

        if RNS.Reticulum.get_instance() is None:
            self.running = False
            self.error = "Reticulum is not running."
            return False

        try:
            id_path = self.storage_dir / "node_identity"
            if self.identity is None:
                if id_path.is_file():
                    self.identity = RNS.Identity.from_file(str(id_path))
                if self.identity is None:
                    self.identity = RNS.Identity()
                    self.identity.to_file(str(id_path))

            if self.destination is None:
                self.destination = RNS.Destination(
                    self.identity,
                    RNS.Destination.IN,
                    RNS.Destination.SINGLE,
                    "nomadnetwork",
                    "node",
                )

            self.reload()
            self.running = True
            self.error = None
            self.announce()
            logger.info("Personal NomadNet node started (%s)", self.destination_hash)
            return True
        except Exception as exc:
            self.running = False
            self.error = f"Failed to start personal node: {exc}"
            logger.exception(self.error)
            return False

    def reload(self) -> None:
        """Scan pages_dir and files_dir and register RNS request handlers."""
        self.ensure_dirs()
        if self.destination is None:
            return
        try:
            import RNS  # type: ignore[import-not-found]
        except ImportError:
            return

        for old_path in self._registered_paths:
            try:
                self.destination.deregister_request_handler(old_path)
            except Exception:
                pass
        self._registered_paths.clear()

        pages = 0
        files = 0

        for p in sorted(self.pages_dir.rglob("*")):
            if p.is_file():
                rel = p.relative_to(self.pages_dir).as_posix()
                req_path = f"/page/{rel}"
                self._register_file_handler(req_path, p, RNS.Destination.ALLOW_ALL)
                pages += 1

        for f in sorted(self.files_dir.rglob("*")):
            if f.is_file():
                rel = f.relative_to(self.files_dir).as_posix()
                req_path = f"/file/{rel}"
                self._register_file_handler(req_path, f, RNS.Destination.ALLOW_ALL)
                files += 1

        self._page_count = pages
        self._file_count = files

    def _register_file_handler(self, req_path: str, file_path: Path, allow: Any) -> None:
        def generator(path: str, data: Any, request_id: Any, link_id: Any, remote_identity: Any, requested_at: Any) -> bytes:
            try:
                return file_path.read_bytes()
            except Exception:
                return b""

        self.destination.register_request_handler(
            req_path,
            response_generator=generator,
            allow=allow,
        )
        self._registered_paths.append(req_path)

    def announce(self) -> bool:
        if not self.running or self.destination is None:
            return False
        self.destination.announce(app_data=self.node_name.encode("utf-8"))
        return True

    def stop(self) -> None:
        self.running = False

    def _resolve_page_path(self, rel_path: str) -> Path:
        clean = rel_path.strip().lstrip("/\\")
        if not clean:
            raise ValueError("Page path is required.")
        root = self.pages_dir.resolve()
        target = (root / clean).resolve()
        if target != root and root not in target.parents:
            raise ValueError("Invalid page path.")
        return target

    def list_pages(self) -> list[str]:
        self.ensure_dirs()
        return [
            p.relative_to(self.pages_dir).as_posix()
            for p in sorted(self.pages_dir.rglob("*"))
            if p.is_file()
        ]

    def read_page(self, rel_path: str) -> str:
        self.ensure_dirs()
        target = self._resolve_page_path(rel_path)
        if not target.is_file():
            raise FileNotFoundError(f"Page not found: {rel_path}")
        return target.read_text(encoding="utf-8")

    def write_page(self, rel_path: str, content: str) -> dict[str, Any]:
        self.ensure_dirs()
        target = self._resolve_page_path(rel_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        if self.running:
            self.reload()
        return {
            "path": target.relative_to(self.pages_dir).as_posix(),
            **self.status(),
        }

    def status(self) -> dict[str, Any]:
        return {
            "enabled": self.enabled,
            "running": self.running,
            "destination_hash": self.destination_hash,
            "node_name": self.node_name,
            "pages_dir": str(self.pages_dir),
            "files_dir": str(self.files_dir),
            "page_count": self._page_count,
            "file_count": self._file_count,
            "error": self.error,
        }

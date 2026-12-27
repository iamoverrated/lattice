"""Embedded in-process Reticulum + FastAPI backend for standalone desktop mode."""

from __future__ import annotations

import logging
import socket
import sys
import threading
import time
from pathlib import Path

logger = logging.getLogger(__name__)

DEFAULT_RNS_CONFIG = """[reticulum]
  enable_transport = False
  share_instance = No
  panic_on_interface_error = No

[logging]
  loglevel = 4

[interfaces]
  [[RMAP Backbone]]
    type = TCPClientInterface
    enabled = Yes
    target_host = rmap.world
    target_port = 4242
"""


def _find_free_port(preferred: int = 18420) -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind(("127.0.0.1", preferred))
            return preferred
        except OSError:
            s.bind(("127.0.0.1", 0))
            return int(s.getsockname()[1])


def _ensure_backend_importable() -> None:
    """Ensure backend/app is importable when running from the monorepo."""
    repo_backend = Path(__file__).resolve().parents[2] / "backend"
    if repo_backend.is_dir() and str(repo_backend) not in sys.path:
        sys.path.insert(0, str(repo_backend))


class EmbeddedBackend:
    """Runs FastAPI + RNS + SQLite in a background thread for standalone desktop use."""

    def __init__(self, data_dir: Path | None = None, port: int = 18420) -> None:
        self.data_dir = data_dir or (Path.home() / ".local" / "share" / "ReticulumClient")
        self.port = _find_free_port(port)
        self.url = f"http://127.0.0.1:{self.port}"
        self._server: object | None = None
        self._thread: threading.Thread | None = None

    def start(self, timeout: float = 10.0) -> str:
        """Start the embedded backend and wait until it accepts connections."""
        _ensure_backend_importable()

        rns_dir = self.data_dir / "reticulum"
        rns_dir.mkdir(parents=True, exist_ok=True)
        config_file = rns_dir / "config"
        if not config_file.exists():
            config_file.write_text(DEFAULT_RNS_CONFIG, encoding="utf-8")

        db_path = self.data_dir / "client.db"
        downloads_dir = self.data_dir / "downloads"
        lxmf_dir = self.data_dir / "lxmf"

        # Both RNS.Reticulum and LXMF.LXMRouter register SIGINT handlers in __init__,
        # which Python flat-out refuses to do outside the main thread. Classic.
        import RNS  # type: ignore[import-not-found]
        RNS.Reticulum(configdir=str(rns_dir))

        import uvicorn
        from app.main import create_app

        fastapi_app = create_app(
            db_path=str(db_path),
            rns_config_dir=str(rns_dir),
            downloads_dir=str(downloads_dir),
            lxmf_dir=str(lxmf_dir),
            enable_rns=True,
        )
        fastapi_app.state.pre_lxmf_service.prepare()

        config = uvicorn.Config(
            fastapi_app,
            host="127.0.0.1",
            port=self.port,
            log_level="warning",
            # uvicorn's default log config needs sys.stdout, which is None in windowed builds.
            log_config=None,
        )
        server = uvicorn.Server(config)
        self._server = server

        self._thread = threading.Thread(target=server.run, daemon=True)
        self._thread.start()

        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                if s.connect_ex(("127.0.0.1", self.port)) == 0:
                    return self.url
            time.sleep(0.05)

        logger.warning("Embedded backend did not bind within %.1fs", timeout)
        return self.url

    def stop(self) -> None:
        """Signal the embedded uvicorn server to shut down cleanly."""
        if self._server is not None:
            setattr(self._server, "should_exit", True)
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=3.0)

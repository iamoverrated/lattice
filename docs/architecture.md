# Architecture

## Overview
Lattice uses a headless daemon + thin clients architecture:

1. Core Backend (backend/app/):
   - `rns_service.py`: Connects to Reticulum (`RNS.Reticulum`), registers announce handlers for `nomadnetwork.node`, `lxmf.delivery`, and `lxmf.propagation`, automatically identifies on outgoing links (`link.identify`), and fetches `.mu` pages and Resource API files.
   - `lxmf_service.py`: Manages persistent `RNS.Identity`, `LXMF.LXMRouter`, inbound/outbound messages, propagation nodes, and 5-minute delivery timeouts.
   - `downloads.py`: Background download queue worker for Reticulum Resource transfers.
   - `micron.py`: Sanitizing Micron (`.mu`) parser producing both HTML (Web UI) and a structured JSON AST (native QML).
   - `db.py`: Thread-safe SQLite (`WAL` mode) persistence for nodes, bookmarks, history, page cache, downloads, messages, friends, block list, and settings.
   - `main.py`: FastAPI REST API + WebSocket hubs (`/ws/announces`, `/ws/downloads`, `/ws/messages`).
2. Desktop Client (desktop/reticulum_desktop/):
   - Standalone PySide6 (Qt 6) + native QML app (`Main.qml`, `DirectoryView.qml`, `BrowserView.qml`, `FilesView.qml`, `ChatView.qml`, `SettingsDialog.qml`).
   - `embedded_backend.py`: Runs FastAPI + RNS + LXMF in-process on a background thread for standalone use, or connects to a remote backend URL.
3. Web UI (web/):
   - Zero-build vanilla JS + CSS frontend served directly by FastAPI at `/` (for Docker or headless server deployments).

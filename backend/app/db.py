"""SQLite persistence layer for the Reticulum Client."""

from __future__ import annotations

import json
import sqlite3
import threading
from pathlib import Path
from typing import Any


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS nodes (
    destination_hash TEXT PRIMARY KEY,
    display_name TEXT NOT NULL DEFAULT '',
    hops INTEGER NOT NULL DEFAULT 0,
    last_seen REAL NOT NULL,
    first_seen REAL NOT NULL,
    announce_count INTEGER NOT NULL DEFAULT 1,
    aspect TEXT NOT NULL DEFAULT 'nomadnetwork.node',
    raw_app_data TEXT
);

CREATE INDEX IF NOT EXISTS idx_nodes_last_seen ON nodes(last_seen DESC);
CREATE INDEX IF NOT EXISTS idx_nodes_display_name ON nodes(display_name);

CREATE TABLE IF NOT EXISTS bookmarks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    address TEXT NOT NULL UNIQUE,
    data_json TEXT,
    created_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    address TEXT NOT NULL,
    title TEXT NOT NULL DEFAULT '',
    visited_at REAL NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_history_visited_at ON history(visited_at DESC);

CREATE TABLE IF NOT EXISTS page_cache (
    address TEXT PRIMARY KEY,
    raw_micron TEXT NOT NULL,
    fetched_at REAL NOT NULL,
    status TEXT NOT NULL DEFAULT 'ok'
);

CREATE TABLE IF NOT EXISTS downloads (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    destination_hash TEXT NOT NULL,
    remote_path TEXT NOT NULL,
    filename TEXT NOT NULL,
    local_path TEXT NOT NULL DEFAULT '',
    mime_type TEXT NOT NULL DEFAULT 'application/octet-stream',
    size_bytes INTEGER NOT NULL DEFAULT 0,
    received_bytes INTEGER NOT NULL DEFAULT 0,
    progress REAL NOT NULL DEFAULT 0.0,
    status TEXT NOT NULL DEFAULT 'queued',
    error TEXT,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL,
    completed_at REAL
);

CREATE INDEX IF NOT EXISTS idx_downloads_created_at ON downloads(created_at DESC);

CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    peer_hash TEXT NOT NULL,
    direction TEXT NOT NULL,
    title TEXT NOT NULL DEFAULT '',
    content TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'received',
    timestamp REAL NOT NULL,
    message_hash TEXT
);

CREATE INDEX IF NOT EXISTS idx_messages_peer_ts ON messages(peer_hash, timestamp ASC);

CREATE TABLE IF NOT EXISTS friends (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    peer_hash TEXT NOT NULL UNIQUE,
    alias TEXT NOT NULL DEFAULT '',
    created_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS blocked_peers (
    peer_hash TEXT PRIMARY KEY,
    reason TEXT NOT NULL DEFAULT '',
    created_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS pinned_sites (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    address TEXT NOT NULL UNIQUE,
    last_synced REAL NOT NULL DEFAULT 0,
    last_status TEXT NOT NULL DEFAULT 'pending',
    created_at REAL NOT NULL
);
"""


class Database:
    """Thread-safe SQLite wrapper for node directory and client state."""

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = str(db_path)
        self._lock = threading.Lock()
        self._conn: sqlite3.Connection | None = None

    def init_db(self) -> None:
        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)

        with self._lock:
            self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
            self._conn.row_factory = sqlite3.Row
            self._conn.execute("PRAGMA journal_mode=WAL;")
            self._conn.execute("PRAGMA synchronous=NORMAL;")
            self._conn.executescript(SCHEMA_SQL)
            # Lightweight schema migration so we don't nuke anyone's existing bookmarks
            cols = {
                row["name"]
                for row in self._conn.execute("PRAGMA table_info(bookmarks)").fetchall()
            }
            if "data_json" not in cols:
                self._conn.execute("ALTER TABLE bookmarks ADD COLUMN data_json TEXT")
            msg_cols = {
                row["name"]
                for row in self._conn.execute("PRAGMA table_info(messages)").fetchall()
            }
            if "attachments_json" not in msg_cols:
                self._conn.execute("ALTER TABLE messages ADD COLUMN attachments_json TEXT NOT NULL DEFAULT '[]'")
            if "delivery_mode" not in msg_cols:
                self._conn.execute("ALTER TABLE messages ADD COLUMN delivery_mode TEXT NOT NULL DEFAULT ''")
            if "stamp_cost" not in msg_cols:
                self._conn.execute("ALTER TABLE messages ADD COLUMN stamp_cost INTEGER NOT NULL DEFAULT 0")
            self._conn.commit()

    def _require_conn(self) -> sqlite3.Connection:
        if self._conn is None:
            raise RuntimeError("Database is not initialized. Call init_db() first.")
        return self._conn

    def upsert_node(
        self,
        destination_hash: str,
        display_name: str,
        hops: int,
        last_seen: float,
        aspect: str = "nomadnetwork.node",
        raw_app_data: str | None = None,
    ) -> dict[str, Any]:
        normalized_hash = destination_hash.strip().lower()
        clean_name = display_name.strip()

        with self._lock:
            conn = self._require_conn()
            conn.execute(
                """
                INSERT INTO nodes (
                    destination_hash,
                    display_name,
                    hops,
                    last_seen,
                    first_seen,
                    announce_count,
                    aspect,
                    raw_app_data
                )
                VALUES (?, ?, ?, ?, ?, 1, ?, ?)
                ON CONFLICT(destination_hash) DO UPDATE SET
                    display_name = CASE
                        WHEN excluded.display_name != '' THEN excluded.display_name
                        ELSE nodes.display_name
                    END,
                    hops = excluded.hops,
                    last_seen = excluded.last_seen,
                    announce_count = nodes.announce_count + 1,
                    aspect = excluded.aspect,
                    raw_app_data = COALESCE(excluded.raw_app_data, nodes.raw_app_data)
                """,
                (
                    normalized_hash,
                    clean_name,
                    hops,
                    last_seen,
                    last_seen,
                    aspect,
                    raw_app_data,
                ),
            )
            conn.commit()
            row = conn.execute(
                "SELECT * FROM nodes WHERE destination_hash = ?",
                (normalized_hash,),
            ).fetchone()
            return dict(row) if row is not None else {}

    def list_nodes(
        self,
        search: str | None = None,
        limit: int = 200,
        offset: int = 0,
        aspect: str | None = None,
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if search and search.strip():
            pattern = f"%{search.strip()}%"
            clauses.append(
                "(destination_hash LIKE ? COLLATE NOCASE OR display_name LIKE ? COLLATE NOCASE)"
            )
            params.extend([pattern, pattern])
        if aspect and aspect.strip():
            clauses.append("aspect = ?")
            params.append(aspect.strip())

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        params.extend([limit, offset])

        with self._lock:
            conn = self._require_conn()
            rows = conn.execute(
                f"""
                SELECT * FROM nodes
                {where_sql}
                ORDER BY last_seen DESC
                LIMIT ? OFFSET ?
                """,
                params,
            ).fetchall()
            return [dict(row) for row in rows]

    def count_nodes(self, search: str | None = None) -> int:
        with self._lock:
            conn = self._require_conn()
            if search and search.strip():
                pattern = f"%{search.strip()}%"
                row = conn.execute(
                    """
                    SELECT COUNT(*) AS cnt FROM nodes
                    WHERE destination_hash LIKE ? COLLATE NOCASE
                       OR display_name LIKE ? COLLATE NOCASE
                    """,
                    (pattern, pattern),
                ).fetchone()
            else:
                row = conn.execute("SELECT COUNT(*) AS cnt FROM nodes").fetchone()
            return int(row["cnt"]) if row is not None else 0

    def get_node(self, destination_hash: str) -> dict[str, Any] | None:
        normalized_hash = destination_hash.strip().lower()
        with self._lock:
            conn = self._require_conn()
            row = conn.execute(
                "SELECT * FROM nodes WHERE destination_hash = ?",
                (normalized_hash,),
            ).fetchone()
            return dict(row) if row is not None else None

    def close(self) -> None:
        with self._lock:
            if self._conn is not None:
                self._conn.close()
                self._conn = None

    # --- Bookmarks ---

    def add_bookmark(
        self,
        title: str,
        address: str,
        created_at: float,
        data: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Insert or update a bookmark by address (with optional request data)."""
        clean_addr = address.strip()
        clean_title = title.strip() or clean_addr
        data_json = json.dumps(data, sort_keys=True) if data else None
        with self._lock:
            conn = self._require_conn()
            conn.execute(
                """
                INSERT INTO bookmarks (title, address, data_json, created_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(address) DO UPDATE SET
                    title = excluded.title,
                    data_json = excluded.data_json
                """,
                (clean_title, clean_addr, data_json, created_at),
            )
            conn.commit()
            row = conn.execute(
                "SELECT * FROM bookmarks WHERE address = ?",
                (clean_addr,),
            ).fetchone()
            return self._bookmark_row_to_dict(row) if row is not None else {}

    @staticmethod
    def _bookmark_row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
        item = dict(row)
        raw_json = item.pop("data_json", None)
        item["data"] = json.loads(raw_json) if raw_json else None
        return item

    def list_bookmarks(self) -> list[dict[str, Any]]:
        with self._lock:
            conn = self._require_conn()
            rows = conn.execute(
                "SELECT * FROM bookmarks ORDER BY created_at DESC"
            ).fetchall()
            return [self._bookmark_row_to_dict(row) for row in rows]

    def delete_bookmark(self, bookmark_id: int) -> bool:
        with self._lock:
            conn = self._require_conn()
            cur = conn.execute("DELETE FROM bookmarks WHERE id = ?", (bookmark_id,))
            conn.commit()
            return cur.rowcount > 0

    # --- History ---

    def add_history(self, address: str, title: str, visited_at: float) -> dict[str, Any]:
        clean_addr = address.strip()
        clean_title = title.strip() or clean_addr
        with self._lock:
            conn = self._require_conn()
            cur = conn.execute(
                "INSERT INTO history (address, title, visited_at) VALUES (?, ?, ?)",
                (clean_addr, clean_title, visited_at),
            )
            conn.commit()
            row = conn.execute(
                "SELECT * FROM history WHERE id = ?",
                (cur.lastrowid,),
            ).fetchone()
            return dict(row) if row is not None else {}

    def list_history(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._lock:
            conn = self._require_conn()
            rows = conn.execute(
                "SELECT * FROM history ORDER BY visited_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [dict(row) for row in rows]

    def clear_history(self) -> None:
        with self._lock:
            conn = self._require_conn()
            conn.execute("DELETE FROM history")
            conn.commit()

    # --- Page Cache ---

    def save_cached_page(
        self,
        address: str,
        raw_micron: str,
        fetched_at: float,
        status: str = "ok",
    ) -> dict[str, Any]:
        clean_addr = address.strip()
        with self._lock:
            conn = self._require_conn()
            conn.execute(
                """
                INSERT INTO page_cache (address, raw_micron, fetched_at, status)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(address) DO UPDATE SET
                    raw_micron = excluded.raw_micron,
                    fetched_at = excluded.fetched_at,
                    status = excluded.status
                """,
                (clean_addr, raw_micron, fetched_at, status),
            )
            conn.commit()
            row = conn.execute(
                "SELECT * FROM page_cache WHERE address = ?",
                (clean_addr,),
            ).fetchone()
            return dict(row) if row is not None else {}

    def get_cached_page(self, address: str) -> dict[str, Any] | None:
        clean_addr = address.strip()
        with self._lock:
            conn = self._require_conn()
            row = conn.execute(
                "SELECT * FROM page_cache WHERE address = ?",
                (clean_addr,),
            ).fetchone()
            return dict(row) if row is not None else None

    # --- Downloads ---

    def create_download(
        self,
        destination_hash: str,
        remote_path: str,
        filename: str,
        mime_type: str,
        created_at: float,
    ) -> dict[str, Any]:
        """Insert a new queued download record."""
        with self._lock:
            conn = self._require_conn()
            cur = conn.execute(
                """
                INSERT INTO downloads (
                    destination_hash, remote_path, filename, mime_type,
                    status, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, 'queued', ?, ?)
                """,
                (
                    destination_hash.strip().lower(),
                    remote_path.strip(),
                    filename.strip(),
                    mime_type,
                    created_at,
                    created_at,
                ),
            )
            conn.commit()
            row = conn.execute(
                "SELECT * FROM downloads WHERE id = ?",
                (cur.lastrowid,),
            ).fetchone()
            return dict(row) if row is not None else {}

    def update_download(
        self,
        download_id: int,
        *,
        status: str | None = None,
        progress: float | None = None,
        received_bytes: int | None = None,
        size_bytes: int | None = None,
        local_path: str | None = None,
        error: str | None = None,
        updated_at: float | None = None,
        completed_at: float | None = None,
    ) -> dict[str, Any] | None:
        """Update fields on an existing download record and return it."""
        fields: list[str] = []
        values: list[Any] = []
        mapping = {
            "status": status,
            "progress": progress,
            "received_bytes": received_bytes,
            "size_bytes": size_bytes,
            "local_path": local_path,
            "error": error,
            "updated_at": updated_at,
            "completed_at": completed_at,
        }
        for col, val in mapping.items():
            if val is not None:
                fields.append(f"{col} = ?")
                values.append(val)

        if not fields:
            return self.get_download(download_id)

        values.append(download_id)
        with self._lock:
            conn = self._require_conn()
            conn.execute(
                f"UPDATE downloads SET {', '.join(fields)} WHERE id = ?",
                values,
            )
            conn.commit()
            row = conn.execute(
                "SELECT * FROM downloads WHERE id = ?",
                (download_id,),
            ).fetchone()
            return dict(row) if row is not None else None

    def get_download(self, download_id: int) -> dict[str, Any] | None:
        with self._lock:
            conn = self._require_conn()
            row = conn.execute(
                "SELECT * FROM downloads WHERE id = ?",
                (download_id,),
            ).fetchone()
            return dict(row) if row is not None else None

    def list_downloads(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._lock:
            conn = self._require_conn()
            rows = conn.execute(
                "SELECT * FROM downloads ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [dict(row) for row in rows]

    def delete_download(self, download_id: int) -> bool:
        with self._lock:
            conn = self._require_conn()
            cur = conn.execute("DELETE FROM downloads WHERE id = ?", (download_id,))
            conn.commit()
            return cur.rowcount > 0

    # --- LXMF Messages ---

    @staticmethod
    def _normalize_message(row: sqlite3.Row | None) -> dict[str, Any]:
        if row is None:
            return {}
        d = dict(row)
        raw_att = d.pop("attachments_json", None) or "[]"
        try:
            d["attachments"] = json.loads(raw_att) if isinstance(raw_att, str) else list(raw_att)
        except Exception:
            d["attachments"] = []
        d["delivery_mode"] = d.get("delivery_mode") or ""
        d["stamp_cost"] = int(d.get("stamp_cost") or 0)
        return d

    def add_message(
        self,
        peer_hash: str,
        direction: str,
        content: str,
        timestamp: float,
        title: str = "",
        status: str = "received",
        message_hash: str | None = None,
        attachments: list[dict[str, Any]] | None = None,
        delivery_mode: str = "",
        stamp_cost: int = 0,
    ) -> dict[str, Any]:
        """Insert an inbound or outbound LXMF message."""
        clean_peer = peer_hash.strip().lower()
        att_json = json.dumps(attachments or [])
        with self._lock:
            conn = self._require_conn()
            cur = conn.execute(
                """
                INSERT INTO messages (
                    peer_hash, direction, title, content, status, timestamp, message_hash,
                    attachments_json, delivery_mode, stamp_cost
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    clean_peer,
                    direction,
                    title.strip(),
                    content,
                    status,
                    timestamp,
                    message_hash,
                    att_json,
                    delivery_mode,
                    int(stamp_cost or 0),
                ),
            )
            conn.commit()
            row = conn.execute(
                "SELECT * FROM messages WHERE id = ?",
                (cur.lastrowid,),
            ).fetchone()
            return self._normalize_message(row)

    def update_message_status(
        self,
        message_id: int,
        status: str,
        message_hash: str | None = None,
        delivery_mode: str | None = None,
        stamp_cost: int | None = None,
    ) -> dict[str, Any] | None:
        """Update delivery status of an outbound LXMF message."""
        with self._lock:
            conn = self._require_conn()
            sets = ["status = ?"]
            params: list[Any] = [status]
            if message_hash is not None:
                sets.append("message_hash = ?")
                params.append(message_hash)
            if delivery_mode is not None:
                sets.append("delivery_mode = ?")
                params.append(delivery_mode)
            if stamp_cost is not None:
                sets.append("stamp_cost = ?")
                params.append(int(stamp_cost))
            params.append(message_id)
            conn.execute(
                f"UPDATE messages SET {', '.join(sets)} WHERE id = ?",
                params,
            )
            conn.commit()
            row = conn.execute(
                "SELECT * FROM messages WHERE id = ?",
                (message_id,),
            ).fetchone()
            return self._normalize_message(row) if row is not None else None

    def list_messages(self, peer_hash: str, limit: int = 200) -> list[dict[str, Any]]:
        """List messages for a peer ordered chronologically."""
        clean_peer = peer_hash.strip().lower()
        with self._lock:
            conn = self._require_conn()
            rows = conn.execute(
                """
                SELECT * FROM (
                    SELECT * FROM messages
                    WHERE peer_hash = ?
                    ORDER BY timestamp DESC, id DESC
                    LIMIT ?
                ) sub
                ORDER BY timestamp ASC, id ASC
                """,
                (clean_peer, limit),
            ).fetchall()
            return [self._normalize_message(row) for row in rows]

    def list_conversations(self) -> list[dict[str, Any]]:
        """Return conversation summaries ordered by latest message."""
        with self._lock:
            conn = self._require_conn()
            rows = conn.execute(
                """
                SELECT
                    m.peer_hash,
                    COALESCE(NULLIF(f.alias, ''), NULLIF(n.display_name, ''), '') AS display_name,
                    m.content AS last_content,
                    m.direction AS last_direction,
                    m.timestamp AS last_timestamp,
                    (SELECT COUNT(*) FROM messages m2 WHERE m2.peer_hash = m.peer_hash) AS message_count
                FROM messages m
                INNER JOIN (
                    SELECT peer_hash, MAX(id) AS max_id
                    FROM messages
                    GROUP BY peer_hash
                ) latest ON m.id = latest.max_id
                LEFT JOIN nodes n ON n.destination_hash = m.peer_hash
                LEFT JOIN friends f ON f.peer_hash = m.peer_hash
                LEFT JOIN blocked_peers b ON b.peer_hash = m.peer_hash
                WHERE b.peer_hash IS NULL
                ORDER BY m.timestamp DESC
                """
            ).fetchall()
            return [dict(row) for row in rows]

    def get_message(self, message_id: int) -> dict[str, Any] | None:
        with self._lock:
            conn = self._require_conn()
            row = conn.execute("SELECT * FROM messages WHERE id = ?", (message_id,)).fetchone()
            return self._normalize_message(row) if row is not None else None

    def clear_conversation(self, peer_hash: str) -> int:
        clean_peer = peer_hash.strip().lower()
        with self._lock:
            conn = self._require_conn()
            cur = conn.execute("DELETE FROM messages WHERE peer_hash = ?", (clean_peer,))
            conn.commit()
            return cur.rowcount

    def fail_stale_sending_messages(self) -> int:
        """Mark any leftover 'sending' messages from previous runs as 'timeout'."""
        with self._lock:
            conn = self._require_conn()
            cur = conn.execute("UPDATE messages SET status = 'timeout' WHERE status = 'sending'")
            conn.commit()
            return cur.rowcount

    # --- Friends ---

    def add_friend(self, peer_hash: str, alias: str, created_at: float) -> dict[str, Any]:
        clean_peer = peer_hash.strip().lower()
        clean_alias = alias.strip() or clean_peer[:12]
        with self._lock:
            conn = self._require_conn()
            conn.execute(
                """
                INSERT INTO friends (peer_hash, alias, created_at)
                VALUES (?, ?, ?)
                ON CONFLICT(peer_hash) DO UPDATE SET alias = excluded.alias
                """,
                (clean_peer, clean_alias, created_at),
            )
            conn.commit()
            row = conn.execute("SELECT * FROM friends WHERE peer_hash = ?", (clean_peer,)).fetchone()
            return dict(row) if row is not None else {}

    def list_friends(self) -> list[dict[str, Any]]:
        with self._lock:
            conn = self._require_conn()
            rows = conn.execute("SELECT * FROM friends ORDER BY created_at DESC").fetchall()
            return [dict(row) for row in rows]

    def delete_friend(self, peer_hash: str) -> bool:
        clean_peer = peer_hash.strip().lower()
        with self._lock:
            conn = self._require_conn()
            cur = conn.execute("DELETE FROM friends WHERE peer_hash = ?", (clean_peer,))
            conn.commit()
            return cur.rowcount > 0

    # --- Blocked Peers ---

    def block_peer(self, peer_hash: str, reason: str, created_at: float) -> dict[str, Any]:
        clean_peer = peer_hash.strip().lower()
        with self._lock:
            conn = self._require_conn()
            conn.execute(
                """
                INSERT INTO blocked_peers (peer_hash, reason, created_at)
                VALUES (?, ?, ?)
                ON CONFLICT(peer_hash) DO UPDATE SET reason = excluded.reason
                """,
                (clean_peer, reason.strip(), created_at),
            )
            conn.commit()
            row = conn.execute("SELECT * FROM blocked_peers WHERE peer_hash = ?", (clean_peer,)).fetchone()
            return dict(row) if row is not None else {}

    def unblock_peer(self, peer_hash: str) -> bool:
        clean_peer = peer_hash.strip().lower()
        with self._lock:
            conn = self._require_conn()
            cur = conn.execute("DELETE FROM blocked_peers WHERE peer_hash = ?", (clean_peer,))
            conn.commit()
            return cur.rowcount > 0

    def is_blocked(self, peer_hash: str) -> bool:
        clean_peer = peer_hash.strip().lower()
        with self._lock:
            conn = self._require_conn()
            row = conn.execute("SELECT 1 FROM blocked_peers WHERE peer_hash = ?", (clean_peer,)).fetchone()
            return row is not None

    def list_blocked(self) -> list[dict[str, Any]]:
        with self._lock:
            conn = self._require_conn()
            rows = conn.execute("SELECT * FROM blocked_peers ORDER BY created_at DESC").fetchall()
            return [dict(row) for row in rows]

    # --- Settings ---

    def set_setting(self, key: str, value: str) -> None:
        with self._lock:
            conn = self._require_conn()
            conn.execute(
                "INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (key, value),
            )
            conn.commit()

    def get_setting(self, key: str) -> str | None:
        with self._lock:
            conn = self._require_conn()
            row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
            return str(row["value"]) if row is not None else None

    # --- Pinned Offline Sites ---

    def list_pinned_sites(self) -> list[dict[str, Any]]:
        with self._lock:
            conn = self._require_conn()
            rows = conn.execute(
                "SELECT * FROM pinned_sites ORDER BY created_at DESC, id DESC"
            ).fetchall()
            return [dict(row) for row in rows]

    def add_pinned_site(self, title: str, address: str, created_at: float) -> dict[str, Any]:
        clean_title = title.strip() or address.strip()
        clean_addr = address.strip()
        with self._lock:
            conn = self._require_conn()
            conn.execute(
                """
                INSERT INTO pinned_sites (title, address, last_synced, last_status, created_at)
                VALUES (?, ?, 0, 'pending', ?)
                ON CONFLICT(address) DO UPDATE SET title = excluded.title
                """,
                (clean_title, clean_addr, created_at),
            )
            conn.commit()
            row = conn.execute(
                "SELECT * FROM pinned_sites WHERE address = ?",
                (clean_addr,),
            ).fetchone()
            return dict(row) if row is not None else {}

    def update_pinned_site_status(
        self, address: str, status: str, last_synced: float | None = None
    ) -> None:
        with self._lock:
            conn = self._require_conn()
            if last_synced is not None:
                conn.execute(
                    "UPDATE pinned_sites SET last_status = ?, last_synced = ? WHERE address = ?",
                    (status, last_synced, address),
                )
            else:
                conn.execute(
                    "UPDATE pinned_sites SET last_status = ? WHERE address = ?",
                    (status, address),
                )
            conn.commit()

    def delete_pinned_site(self, site_id: int) -> bool:
        with self._lock:
            conn = self._require_conn()
            cur = conn.execute("DELETE FROM pinned_sites WHERE id = ?", (site_id,))
            conn.commit()
            return cur.rowcount > 0

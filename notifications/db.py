# -*- coding: utf-8 -*-
import sqlite3
import time
import json
from typing import Optional, Dict, Any, List

from notifications.config import db_path

_conn: Optional[sqlite3.Connection] = None


def conn() -> sqlite3.Connection:
    global _conn
    if _conn is None:
        _conn = sqlite3.connect(db_path(), check_same_thread=False, timeout=30)
        _conn.row_factory = sqlite3.Row
        _conn.execute("PRAGMA journal_mode=WAL")
        _conn.execute("PRAGMA synchronous=NORMAL")
        init_db(_conn)
    return _conn


def init_db(c: sqlite3.Connection = None) -> None:
    c = c or conn()
    c.executescript("""
    CREATE TABLE IF NOT EXISTS notify_subscriptions (
        user_id INTEGER NOT NULL,
        bot_key TEXT NOT NULL,
        enabled INTEGER NOT NULL DEFAULT 1,
        quiet_hours INTEGER NOT NULL DEFAULT 0,
        updated_at INTEGER NOT NULL,
        PRIMARY KEY (user_id, bot_key)
    );

    CREATE TABLE IF NOT EXISTS notify_events (
        event_id TEXT PRIMARY KEY,
        bot_key TEXT NOT NULL,
        user_id INTEGER NOT NULL,
        event_type TEXT NOT NULL,
        payload_json TEXT NOT NULL,
        created_at INTEGER NOT NULL
    );

    CREATE TABLE IF NOT EXISTS notify_deliveries (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        event_id TEXT NOT NULL,
        bot_key TEXT NOT NULL,
        user_id INTEGER NOT NULL,
        status TEXT NOT NULL, -- pending/sent/failed/skipped
        error TEXT DEFAULT '',
        attempts INTEGER NOT NULL DEFAULT 0,
        created_at INTEGER NOT NULL,
        sent_at INTEGER DEFAULT 0,
        UNIQUE(event_id, user_id)
    );

    CREATE INDEX IF NOT EXISTS idx_notify_deliveries_status ON notify_deliveries(status, bot_key, created_at);

    CREATE TABLE IF NOT EXISTS notify_audit (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ts INTEGER NOT NULL,
        action TEXT NOT NULL,
        actor_id INTEGER DEFAULT 0,
        target_id INTEGER DEFAULT 0,
        details TEXT DEFAULT ''
    );
    CREATE INDEX IF NOT EXISTS idx_notify_audit_ts ON notify_audit(ts DESC);
    """)
    c.commit()


def is_subscribed(user_id: int, bot_key: str) -> bool:
    row = conn().execute(
        "SELECT enabled FROM notify_subscriptions WHERE user_id=? AND bot_key=?",
        (int(user_id), bot_key),
    ).fetchone()
    if row is None:
        return True  # default subscribed
    return bool(row["enabled"])


def set_subscription(user_id: int, bot_key: str, enabled: bool) -> None:
    c = conn()
    c.execute(
        """
        INSERT INTO notify_subscriptions(user_id, bot_key, enabled, quiet_hours, updated_at)
        VALUES(?,?,?,?,?)
        ON CONFLICT(user_id, bot_key) DO UPDATE SET enabled=excluded.enabled, updated_at=excluded.updated_at
        """,
        (int(user_id), bot_key, 1 if enabled else 0, 0, int(time.time())),
    )
    c.commit()


def event_exists(event_id: str) -> bool:
    row = conn().execute("SELECT 1 FROM notify_events WHERE event_id=?", (event_id,)).fetchone()
    return row is not None


def record_event(event_id: str, bot_key: str, user_id: int, event_type: str, payload: Dict[str, Any]) -> bool:
    """Returns True if created, False if duplicate."""
    c = conn()
    try:
        c.execute(
            "INSERT INTO notify_events(event_id, bot_key, user_id, event_type, payload_json, created_at) VALUES(?,?,?,?,?,?)",
            (event_id, bot_key, int(user_id), event_type, json.dumps(payload, ensure_ascii=False), int(time.time())),
        )
        c.execute(
            "INSERT OR IGNORE INTO notify_deliveries(event_id, bot_key, user_id, status, error, attempts, created_at) VALUES(?,?,?,?,?,?,?)",
            (event_id, bot_key, int(user_id), "pending", "", 0, int(time.time())),
        )
        c.commit()
        return True
    except sqlite3.IntegrityError:
        return False


def fetch_pending(bot_key: str, limit: int = 20) -> List[sqlite3.Row]:
    return conn().execute(
        "SELECT * FROM notify_deliveries WHERE bot_key=? AND status='pending' ORDER BY id ASC LIMIT ?",
        (bot_key, int(limit)),
    ).fetchall()


def get_event(event_id: str) -> Optional[sqlite3.Row]:
    return conn().execute("SELECT * FROM notify_events WHERE event_id=?", (event_id,)).fetchone()


def mark_delivery(event_id: str, user_id: int, status: str, error: str = "") -> None:
    c = conn()
    c.execute(
        """
        UPDATE notify_deliveries
        SET status=?, error=?, attempts=attempts+1, sent_at=CASE WHEN ?='sent' THEN ? ELSE sent_at END
        WHERE event_id=? AND user_id=?
        """,
        (status, (error or "")[:500], status, int(time.time()), event_id, int(user_id)),
    )
    c.commit()


def pause_pending(bot_key: str, error: str = "paused") -> int:
    """Mark pending deliveries as failed to stop queue drain (used on anti-spam quarantine)."""
    c = conn()
    cur = c.execute(
        "UPDATE notify_deliveries SET status='failed', error=?, attempts=attempts+1 WHERE bot_key=? AND status='pending'",
        ((error or "paused")[:500], bot_key),
    )
    c.commit()
    return int(cur.rowcount or 0)

def audit(action: str, actor_id: int = 0, target_id: int = 0, details: str = "") -> None:
    try:
        c = conn()
        c.execute(
            "INSERT INTO notify_audit(ts, action, actor_id, target_id, details) VALUES(?,?,?,?,?)",
            (int(time.time()), str(action), int(actor_id or 0), int(target_id or 0), str(details or "")[:1000]),
        )
        c.commit()
    except Exception:
        pass

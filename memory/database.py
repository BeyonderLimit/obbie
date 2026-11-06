"""SQLite persistence layer (spec §6).

WAL mode, foreign-key enforcement, the initial schema, FTS5 message search,
and a migration runner. Migrations are ordered by version number and must
preserve existing data.
"""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from core.config import Settings, resolve_path

log = logging.getLogger("obbie.db")

SCHEMA_V1 = """
CREATE TABLE IF NOT EXISTS conversations (
    id INTEGER PRIMARY KEY,
    session_id TEXT NOT NULL,
    started_at TEXT NOT NULL,
    ended_at TEXT,
    source TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY,
    conversation_id INTEGER NOT NULL,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY(conversation_id) REFERENCES conversations(id)
);

CREATE TABLE IF NOT EXISTS memories (
    id INTEGER PRIMARY KEY,
    category TEXT NOT NULL,
    key TEXT NOT NULL,
    value TEXT NOT NULL,
    importance REAL DEFAULT 0.5,
    confidence REAL DEFAULT 1.0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    expires_at TEXT,
    source TEXT,
    active INTEGER DEFAULT 1
);
CREATE INDEX IF NOT EXISTS idx_memories_category ON memories(category);
CREATE INDEX IF NOT EXISTS idx_memories_key ON memories(key);

CREATE TABLE IF NOT EXISTS scheduled_events (
    id INTEGER PRIMARY KEY,
    event_type TEXT NOT NULL,
    title TEXT NOT NULL,
    payload TEXT,
    scheduled_at TEXT NOT NULL,
    timezone TEXT NOT NULL,
    recurrence TEXT,
    priority INTEGER DEFAULT 2,
    status TEXT DEFAULT 'pending',
    created_at TEXT NOT NULL,
    completed_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_scheduled_events_time
ON scheduled_events(scheduled_at, status);

CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY,
    event_id INTEGER,
    message TEXT NOT NULL,
    priority INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    expires_at TEXT,
    status TEXT DEFAULT 'pending',
    delivered_at TEXT,
    FOREIGN KEY(event_id) REFERENCES scheduled_events(id)
);

CREATE TABLE IF NOT EXISTS execution_history (
    id INTEGER PRIMARY KEY,
    intent_id TEXT NOT NULL,
    slots_json TEXT,
    success INTEGER NOT NULL,
    result_json TEXT,
    error_message TEXT,
    created_at TEXT NOT NULL,
    execution_time_ms INTEGER
);

CREATE TABLE IF NOT EXISTS system_state (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE VIRTUAL TABLE IF NOT EXISTS message_search
USING fts5(content, tokenize='unicode61');
"""


class Database:
    """Async wrapper around sqlite3 for the Obbie schema."""

    def __init__(self, settings: Settings | None = None, path: str | None = None):
        if path is None:
            db = (settings.memory.database if settings else "data/obbie.db")
            path = str(resolve_path(db))
        self.path = Path(path)
        self._conn: Any = None
        self._lock = asyncio.Lock()

    async def initialize(self, migrations: list[str] | None = None) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = await asyncio.to_thread(self._connect, self.path)
        for statement in SCHEMA_V1.split(";"):
            if statement.strip():
                async with self._lock:
                    await asyncio.to_thread(self._execute, statement)
        await self._apply_migrations(migrations or [])
        log.info("database ready at %s", self.path)

    @staticmethod
    def _connect(path: Path):
        import sqlite3

        conn = sqlite3.connect(str(path), check_same_thread=False)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        conn.row_factory = sqlite3.Row
        conn.commit()
        return conn

    def _execute(self, statement: str, params: tuple = ()) -> None:
        assert self._conn is not None
        self._conn.execute(statement, params)
        self._conn.commit()

    async def run(self, sql: str, params: tuple = ()) -> None:
        async with self._lock:
            await asyncio.to_thread(self._execute, sql, params)

    async def fetch_all(self, sql: str, params: tuple = ()) -> list[dict]:
        assert self._conn is not None
        async with self._lock:
            cur = await asyncio.to_thread(self._conn.execute, sql, params)
            rows = cur.fetchall()
        return [dict(r) for r in rows]

    async def fetch_one(self, sql: str, params: tuple = ()) -> dict | None:
        rows = await self.fetch_all(sql, params)
        return rows[0] if rows else None

    async def _apply_migrations(self, migrations: list[str]) -> None:
        """Apply ordered migrations, tracking applied versions in system_state."""
        existing = await self.fetch_all("SELECT * FROM system_state")
        applied = {row["key"] for row in existing}
        for i, migration_sql in enumerate(migrations, start=1):
            key = f"migration:{i}"
            if key in applied:
                continue
            await self.run(migration_sql)
            await self.run(
                "INSERT OR REPLACE INTO system_state(key, value, updated_at) "
                "VALUES (?, ?, ?)",
                (key, "applied", datetime.now(timezone.utc).isoformat()),
            )
            log.info("applied migration %s", key)

    # --- Conversation persistence (used by M5+)
    async def start_conversation(self, session_id: str, source: str = "text") -> int:
        await self.run(
            "INSERT INTO conversations(session_id, started_at, source) VALUES (?, ?, ?)",
            (session_id, datetime.now(timezone.utc).isoformat(), source),
        )
        row = await self.fetch_one(
            "SELECT id FROM conversations ORDER BY id DESC LIMIT 1"
        )
        return row["id"]

    async def add_message(
        self, conversation_id: int, role: str, content: str
    ) -> None:
        now = datetime.now(timezone.utc).isoformat()
        await self.run(
            "INSERT INTO messages(conversation_id, role, content, created_at) "
            "VALUES (?, ?, ?, ?)",
            (conversation_id, role, content, now),
        )
        await self.run(
            "INSERT INTO message_search(content) VALUES (?)", (content,)
        )

    async def search_messages(self, query: str, limit: int = 10) -> list[dict]:
        return await self.fetch_all(
            "SELECT * FROM message_search WHERE message_search MATCH ? LIMIT ?",
            (query, limit),
        )

    # --- Long-term memory
    async def remember(
        self, category: str, key: str, value: str,
        importance: float = 0.5, source: str | None = None,
        expires_at: str | None = None,
    ) -> None:
        """Store or consolidate a fact; duplicates are updated, not stacked."""
        now = datetime.now(timezone.utc).isoformat()
        existing = await self.fetch_one(
            "SELECT id FROM memories WHERE category=? AND key=? AND active=1",
            (category, key),
        )
        if existing:
            await self.run(
                "UPDATE memories SET value=?, importance=?, updated_at=?, expires_at=? "
                "WHERE id=?",
                (value, importance, now, expires_at, existing["id"]),
            )
            return
        await self.run(
            "INSERT INTO memories(category, key, value, importance, confidence, "
            "created_at, updated_at, expires_at, source, active) "
            "VALUES (?, ?, ?, ?, 1.0, ?, ?, ?, ?, 1)",
            (category, key, value, importance, now, now, expires_at, source),
        )

    async def recall(self, category: str | None = None, key: str | None = None) -> list[dict]:
        """Retrieve active memories, honoring expiry."""
        now = datetime.now(timezone.utc).isoformat()
        sql = ("SELECT * FROM memories WHERE active=1 "
               "AND (expires_at IS NULL OR expires_at > ?)")
        params: list[Any] = [now]
        if category:
            sql += " AND category=?"
            params.append(category)
        if key:
            sql += " AND key=?"
            params.append(key)
        sql += " ORDER BY importance DESC, updated_at DESC"
        return await self.fetch_all(sql, tuple(params))

    async def forget(self, category: str, key: str) -> int:
        cur = await self.fetch_all(
            "SELECT id FROM memories WHERE category=? AND key=?", (category, key)
        )
        for row in cur:
            await self.run("DELETE FROM memories WHERE id=?", (row["id"],))
        return len(cur)

    async def record_execution(
        self, intent_id: str, slots: dict, result: dict
    ) -> None:
        import json

        now = datetime.now(timezone.utc).isoformat()
        success_flag = 1 if result.get("success") else 0
        await self.run(
            "INSERT INTO execution_history(intent_id, slots_json, success, "
            "result_json, error_message, created_at, execution_time_ms) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                intent_id, json.dumps(slots), success_flag,
                json.dumps(result, default=str)[:2000],
                result.get("error"), now, result.get("execution_time_ms"),
            ),
        )

    async def close(self) -> None:
        if self._conn is not None:
            await asyncio.to_thread(self._conn.close)
            self._conn = None

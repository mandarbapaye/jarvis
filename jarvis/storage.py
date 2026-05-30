from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import os
import sqlite3
from typing import Any, Iterable


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class JarvisStore:
    def __init__(self, db_path: str) -> None:
        self.db_path = db_path

    @contextmanager
    def connect(self) -> Iterable[sqlite3.Connection]:
        directory = os.path.dirname(self.db_path)
        if directory:
            os.makedirs(directory, exist_ok=True)
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        try:
            yield connection
            connection.commit()
        finally:
            connection.close()

    def initialize(self) -> None:
        with self.connect() as db:
            db.executescript(
                """
                PRAGMA journal_mode=WAL;

                CREATE TABLE IF NOT EXISTS family_members (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    phone TEXT UNIQUE,
                    role TEXT NOT NULL DEFAULT 'family',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    channel TEXT NOT NULL,
                    external_id TEXT UNIQUE,
                    sender TEXT NOT NULL,
                    body TEXT NOT NULL,
                    direction TEXT NOT NULL,
                    response TEXT,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS grocery_items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    item TEXT NOT NULL,
                    quantity TEXT,
                    requested_by TEXT,
                    status TEXT NOT NULL DEFAULT 'open',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS chores (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    chore TEXT NOT NULL,
                    person TEXT,
                    notes TEXT,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    event_time TEXT,
                    notes TEXT,
                    created_by TEXT,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS gratitude_entries (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    person TEXT,
                    entry TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS saved_articles (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    url TEXT,
                    summary TEXT,
                    tags TEXT,
                    saved_by TEXT,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS memories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    kind TEXT NOT NULL,
                    content TEXT NOT NULL,
                    source TEXT,
                    created_at TEXT NOT NULL
                );
                """
            )

    def add_message(
        self,
        channel: str,
        sender: str,
        body: str,
        direction: str,
        response: str | None = None,
        external_id: str | None = None,
    ) -> None:
        with self.connect() as db:
            db.execute(
                """
                INSERT OR IGNORE INTO messages (
                    channel, external_id, sender, body, direction, response, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (channel, external_id, sender, body, direction, response, utc_now()),
            )

    def add_grocery_item(
        self, item: str, quantity: str | None, requested_by: str | None
    ) -> dict[str, Any]:
        now = utc_now()
        with self.connect() as db:
            cursor = db.execute(
                """
                INSERT INTO grocery_items (
                    item, quantity, requested_by, status, created_at, updated_at
                )
                VALUES (?, ?, ?, 'open', ?, ?)
                """,
                (item, quantity, requested_by, now, now),
            )
            row = db.execute(
                "SELECT * FROM grocery_items WHERE id = ?", (cursor.lastrowid,)
            ).fetchone()
            return dict(row)

    def get_grocery_item(self, item_id: int) -> dict[str, Any]:
        with self.connect() as db:
            row = db.execute(
                "SELECT * FROM grocery_items WHERE id = ?", (item_id,)
            ).fetchone()
            if row is None:
                raise KeyError(f"No grocery item with id {item_id}")
            return dict(row)

    def list_grocery_items(self, status: str = "open") -> list[dict[str, Any]]:
        with self.connect() as db:
            rows = db.execute(
                """
                SELECT * FROM grocery_items
                WHERE status = ?
                ORDER BY created_at ASC, id ASC
                """,
                (status,),
            ).fetchall()
            return [dict(row) for row in rows]

    def complete_grocery_item(self, item_name: str) -> dict[str, Any] | None:
        with self.connect() as db:
            row = db.execute(
                """
                SELECT * FROM grocery_items
                WHERE status = 'open' AND lower(item) LIKE lower(?)
                ORDER BY created_at ASC
                LIMIT 1
                """,
                (f"%{item_name}%",),
            ).fetchone()
            if row is None:
                return None
            db.execute(
                """
                UPDATE grocery_items
                SET status = 'done', updated_at = ?
                WHERE id = ?
                """,
                (utc_now(), row["id"]),
            )
            return dict(row)

    def log_chore(
        self, chore: str, person: str | None = None, notes: str | None = None
    ) -> dict[str, Any]:
        with self.connect() as db:
            cursor = db.execute(
                """
                INSERT INTO chores (chore, person, notes, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (chore, person, notes, utc_now()),
            )
            row = db.execute(
                "SELECT * FROM chores WHERE id = ?", (cursor.lastrowid,)
            ).fetchone()
            return dict(row)

    def get_chore(self, chore_id: int) -> dict[str, Any]:
        with self.connect() as db:
            row = db.execute("SELECT * FROM chores WHERE id = ?", (chore_id,)).fetchone()
            if row is None:
                raise KeyError(f"No chore with id {chore_id}")
            return dict(row)

    def list_chores(self, limit: int = 10) -> list[dict[str, Any]]:
        with self.connect() as db:
            rows = db.execute(
                """
                SELECT * FROM chores
                ORDER BY created_at DESC, id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
            return [dict(row) for row in rows]

    def add_event(
        self,
        title: str,
        event_time: str | None = None,
        notes: str | None = None,
        created_by: str | None = None,
    ) -> dict[str, Any]:
        with self.connect() as db:
            cursor = db.execute(
                """
                INSERT INTO events (title, event_time, notes, created_by, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (title, event_time, notes, created_by, utc_now()),
            )
            row = db.execute(
                "SELECT * FROM events WHERE id = ?", (cursor.lastrowid,)
            ).fetchone()
            return dict(row)

    def get_event(self, event_id: int) -> dict[str, Any]:
        with self.connect() as db:
            row = db.execute("SELECT * FROM events WHERE id = ?", (event_id,)).fetchone()
            if row is None:
                raise KeyError(f"No event with id {event_id}")
            return dict(row)

    def list_events(self, limit: int = 10) -> list[dict[str, Any]]:
        with self.connect() as db:
            rows = db.execute(
                """
                SELECT * FROM events
                ORDER BY created_at DESC, id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
            return [dict(row) for row in rows]

    def add_gratitude(self, entry: str, person: str | None = None) -> dict[str, Any]:
        with self.connect() as db:
            cursor = db.execute(
                """
                INSERT INTO gratitude_entries (person, entry, created_at)
                VALUES (?, ?, ?)
                """,
                (person, entry, utc_now()),
            )
            row = db.execute(
                "SELECT * FROM gratitude_entries WHERE id = ?", (cursor.lastrowid,)
            ).fetchone()
            return dict(row)

    def get_gratitude(self, gratitude_id: int) -> dict[str, Any]:
        with self.connect() as db:
            row = db.execute(
                "SELECT * FROM gratitude_entries WHERE id = ?", (gratitude_id,)
            ).fetchone()
            if row is None:
                raise KeyError(f"No gratitude entry with id {gratitude_id}")
            return dict(row)

    def list_gratitude(self, limit: int = 10) -> list[dict[str, Any]]:
        with self.connect() as db:
            rows = db.execute(
                """
                SELECT * FROM gratitude_entries
                ORDER BY created_at DESC, id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
            return [dict(row) for row in rows]

    def save_article(
        self,
        title: str,
        url: str | None,
        summary: str | None,
        tags: str | None,
        saved_by: str | None = None,
    ) -> dict[str, Any]:
        with self.connect() as db:
            cursor = db.execute(
                """
                INSERT INTO saved_articles (
                    title, url, summary, tags, saved_by, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (title, url, summary, tags, saved_by, utc_now()),
            )
            row = db.execute(
                "SELECT * FROM saved_articles WHERE id = ?", (cursor.lastrowid,)
            ).fetchone()
            return dict(row)

    def get_article(self, article_id: int) -> dict[str, Any]:
        with self.connect() as db:
            row = db.execute(
                "SELECT * FROM saved_articles WHERE id = ?", (article_id,)
            ).fetchone()
            if row is None:
                raise KeyError(f"No saved article with id {article_id}")
            return dict(row)

    def search_articles(self, query: str, limit: int = 10) -> list[dict[str, Any]]:
        like = f"%{query}%"
        with self.connect() as db:
            rows = db.execute(
                """
                SELECT * FROM saved_articles
                WHERE title LIKE ? OR url LIKE ? OR summary LIKE ? OR tags LIKE ?
                ORDER BY created_at DESC, id DESC
                LIMIT ?
                """,
                (like, like, like, like, limit),
            ).fetchall()
            return [dict(row) for row in rows]

    def list_articles(self, limit: int = 10) -> list[dict[str, Any]]:
        with self.connect() as db:
            rows = db.execute(
                """
                SELECT * FROM saved_articles
                ORDER BY created_at DESC, id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
            return [dict(row) for row in rows]

    def add_memory(
        self, kind: str, content: str, source: str | None = None
    ) -> dict[str, Any]:
        with self.connect() as db:
            cursor = db.execute(
                """
                INSERT INTO memories (kind, content, source, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (kind, content, source, utc_now()),
            )
            row = db.execute(
                "SELECT * FROM memories WHERE id = ?", (cursor.lastrowid,)
            ).fetchone()
            return dict(row)

    def snapshot(self) -> dict[str, Any]:
        return {
            "grocery": self.list_grocery_items(),
            "chores": self.list_chores(8),
            "events": self.list_events(8),
            "gratitude": self.list_gratitude(8),
            "articles": self.list_articles(8),
        }

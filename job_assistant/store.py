from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path


class JobStore:
    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS seen_jobs (
                    dedupe_key TEXT PRIMARY KEY,
                    source_board TEXT NOT NULL,
                    job_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    first_seen_at TEXT NOT NULL,
                    notified_at TEXT
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS meta (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def is_seen(self, dedupe_key: str) -> bool:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT 1 FROM seen_jobs WHERE dedupe_key = ?",
                (dedupe_key,),
            ).fetchone()
        return row is not None

    def mark_seen(
        self,
        dedupe_key: str,
        source_board: str,
        job_id: str,
        title: str,
        notified: bool = False,
    ) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR IGNORE INTO seen_jobs (
                    dedupe_key, source_board, job_id, title, first_seen_at, notified_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    dedupe_key,
                    source_board,
                    job_id,
                    title,
                    now,
                    now if notified else None,
                ),
            )
            if notified:
                conn.execute(
                    "UPDATE seen_jobs SET notified_at = ? WHERE dedupe_key = ?",
                    (now, dedupe_key),
                )
            conn.commit()

    def count_seen(self) -> int:
        with self._connect() as conn:
            row = conn.execute("SELECT COUNT(*) AS count FROM seen_jobs").fetchone()
        return int(row["count"]) if row else 0

    def all_seen_keys(self) -> set[str]:
        with self._connect() as conn:
            rows = conn.execute("SELECT dedupe_key FROM seen_jobs").fetchall()
        return {str(row["dedupe_key"]) for row in rows}

    def get_meta(self, key: str) -> str | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT value FROM meta WHERE key = ?",
                (key,),
            ).fetchone()
        return str(row["value"]) if row else None

    def set_meta(self, key: str, value: str) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO meta (key, value) VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value
                """,
                (key, value),
            )
            conn.commit()

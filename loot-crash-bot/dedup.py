"""Deduplication: don't repost the same product within 24 hours.

Uses a tiny SQLite file (posted.db). No server, no extra dependency.
"""
import logging
import sqlite3
import time

log = logging.getLogger(__name__)


class Dedup:
    def __init__(self, db_path: str = "posted.db", hours: int = 24):
        self.db_path = db_path
        self.hours = hours
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.execute(
            "CREATE TABLE IF NOT EXISTS posted "
            "(url TEXT PRIMARY KEY, posted_at REAL)"
        )
        self._conn.commit()

    def seen_recently(self, url: str) -> bool:
        """True if this URL was posted within the dedup window."""
        row = self._conn.execute(
            "SELECT posted_at FROM posted WHERE url = ?", (url,)
        ).fetchone()
        if not row:
            return False
        return (time.time() - row[0]) < self.hours * 3600

    def mark_posted(self, url: str) -> None:
        self._conn.execute(
            "INSERT OR REPLACE INTO posted (url, posted_at) VALUES (?, ?)",
            (url, time.time()),
        )
        self._conn.commit()

    def prune(self) -> None:
        """Drop entries older than the window, so the file stays small."""
        cutoff = time.time() - self.hours * 3600
        self._conn.execute("DELETE FROM posted WHERE posted_at < ?", (cutoff,))
        self._conn.commit()

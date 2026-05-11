"""Database initialisation helpers for the Telegram agent."""

from __future__ import annotations

from pathlib import Path

import aiosqlite

_SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"


async def init_db(db_path: str) -> None:
    """Create the database schema at ``db_path`` if it does not yet exist.

    The function is idempotent: running it multiple times against the same
    database is safe because the schema uses ``CREATE TABLE IF NOT EXISTS``
    / ``CREATE INDEX IF NOT EXISTS``.  The function also switches the
    database into WAL journal mode, which is a persistent file-level
    setting and so only needs to be issued once per database file.
    """
    schema_sql = _SCHEMA_PATH.read_text(encoding="utf-8")
    async with aiosqlite.connect(db_path) as db:
        # WAL improves read/write concurrency between the scheduler's poll
        # loop and user command handlers. It is persisted in the database
        # file, so subsequent connections inherit it automatically.
        await db.execute("PRAGMA journal_mode = WAL")
        await db.executescript(schema_sql)
        await db.commit()


__all__ = ["init_db"]

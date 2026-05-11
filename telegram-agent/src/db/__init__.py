"""Database initialisation helpers for the Telegram agent."""

from __future__ import annotations

from pathlib import Path

import aiosqlite

_SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"


async def init_db(db_path: str) -> None:
    """Create the database schema at ``db_path`` if it does not yet exist.

    The function is idempotent: running it multiple times against the same
    database is safe because the schema uses ``CREATE TABLE IF NOT EXISTS``
    / ``CREATE INDEX IF NOT EXISTS``.
    """
    schema_sql = _SCHEMA_PATH.read_text(encoding="utf-8")
    async with aiosqlite.connect(db_path) as db:
        await db.executescript(schema_sql)
        await db.commit()


__all__ = ["init_db"]

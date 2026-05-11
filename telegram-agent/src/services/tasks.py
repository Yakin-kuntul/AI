"""Task persistence layer backed by SQLite (via aiosqlite)."""

from __future__ import annotations

from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import AsyncIterator, Optional

import aiosqlite

from ..db import init_db

_ISO_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
# Block waiting for a writer for up to 5 s before raising SQLITE_BUSY.
# Paired with WAL journal mode (enabled inside ``init_db``), this removes
# virtually all lock contention between the scheduler tick and user commands.
_BUSY_TIMEOUT_MS = 5000


def _to_iso(dt: Optional[datetime]) -> Optional[str]:
    """Serialise a datetime to an ISO 8601 UTC string with a ``Z`` suffix."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        # Treat naive datetimes as UTC rather than silently corrupting them.
        dt = dt.replace(tzinfo=timezone.utc)
    else:
        dt = dt.astimezone(timezone.utc)
    return dt.strftime(_ISO_FORMAT)


def _from_iso(value: Optional[str]) -> Optional[datetime]:
    """Parse an ISO 8601 UTC string produced by :func:`_to_iso`."""
    if value is None:
        return None
    # Accept both 'Z' and explicit '+00:00' suffixes for forward compatibility.
    text = value.replace("Z", "+00:00") if value.endswith("Z") else value
    dt = datetime.fromisoformat(text)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


@dataclass(frozen=True)
class Task:
    """A single task row."""

    id: int
    user_id: int
    description: str
    due_at: Optional[datetime]
    status: str
    created_at: Optional[datetime]
    reminded_at: Optional[datetime]


def _row_to_task(row: aiosqlite.Row) -> Task:
    return Task(
        id=row["id"],
        user_id=row["user_id"],
        description=row["description"],
        due_at=_from_iso(row["due_at"]),
        status=row["status"],
        created_at=_from_iso(row["created_at"]),
        reminded_at=_from_iso(row["reminded_at"]),
    )


class TaskService:
    """Async CRUD helper for the ``tasks`` table."""

    def __init__(self, db_path: str) -> None:
        self.db_path = db_path

    async def init(self) -> None:
        """Ensure the schema exists. Safe to call more than once."""
        await init_db(self.db_path)

    # --------------------------------------------------------------- connect

    @asynccontextmanager
    async def _connect(
        self, *, row_factory: bool = False
    ) -> AsyncIterator[aiosqlite.Connection]:
        """Open a connection with WAL-friendly pragmas applied.

        WAL mode is persisted in the database file by ``init_db`` so we do
        not need to re-issue it here, but ``busy_timeout`` is a
        per-connection pragma so every new connection must set it.
        """
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(f"PRAGMA busy_timeout = {_BUSY_TIMEOUT_MS}")
            if row_factory:
                db.row_factory = aiosqlite.Row
            yield db

    # ------------------------------------------------------------------ CRUD

    async def add_task(
        self,
        user_id: int,
        description: str,
        due_at: Optional[datetime],
    ) -> int:
        async with self._connect() as db:
            cursor = await db.execute(
                "INSERT INTO tasks (user_id, description, due_at) VALUES (?, ?, ?)",
                (user_id, description, _to_iso(due_at)),
            )
            await db.commit()
            task_id = cursor.lastrowid
            await cursor.close()
        assert task_id is not None
        return int(task_id)

    async def list_tasks(
        self,
        user_id: int,
        include_done: bool = False,
    ) -> list[Task]:
        query = (
            "SELECT id, user_id, description, due_at, status, created_at, reminded_at"
            " FROM tasks WHERE user_id = ?"
        )
        params: tuple = (user_id,)
        if not include_done:
            query += " AND status = 'pending'"
        query += " ORDER BY (due_at IS NULL), due_at ASC, id ASC"

        async with self._connect(row_factory=True) as db:
            async with db.execute(query, params) as cursor:
                rows = await cursor.fetchall()
        return [_row_to_task(row) for row in rows]

    async def get_task(self, task_id: int, user_id: int) -> Optional[Task]:
        async with self._connect(row_factory=True) as db:
            async with db.execute(
                "SELECT id, user_id, description, due_at, status, created_at,"
                " reminded_at FROM tasks WHERE id = ? AND user_id = ?",
                (task_id, user_id),
            ) as cursor:
                row = await cursor.fetchone()
        if row is None:
            return None
        return _row_to_task(row)

    async def mark_done(self, task_id: int, user_id: int) -> bool:
        async with self._connect() as db:
            cursor = await db.execute(
                "UPDATE tasks SET status = 'done'"
                " WHERE id = ? AND user_id = ? AND status = 'pending'",
                (task_id, user_id),
            )
            await db.commit()
            changed = cursor.rowcount or 0
            await cursor.close()
        return changed > 0

    async def delete_task(self, task_id: int, user_id: int) -> bool:
        async with self._connect() as db:
            cursor = await db.execute(
                "DELETE FROM tasks WHERE id = ? AND user_id = ?",
                (task_id, user_id),
            )
            await db.commit()
            changed = cursor.rowcount or 0
            await cursor.close()
        return changed > 0

    # -------------------------------------------------------------- Reminders

    async def list_due_tasks(self, before: datetime) -> list[Task]:
        """Return pending tasks that are due at/before ``before`` and not yet reminded."""
        async with self._connect(row_factory=True) as db:
            async with db.execute(
                "SELECT id, user_id, description, due_at, status, created_at,"
                " reminded_at FROM tasks"
                " WHERE status = 'pending'"
                "   AND due_at IS NOT NULL"
                "   AND due_at <= ?"
                "   AND reminded_at IS NULL"
                " ORDER BY due_at ASC, id ASC",
                (_to_iso(before),),
            ) as cursor:
                rows = await cursor.fetchall()
        return [_row_to_task(row) for row in rows]

    async def mark_reminded(self, task_id: int) -> None:
        timestamp = _to_iso(datetime.now(tz=timezone.utc))
        async with self._connect() as db:
            await db.execute(
                "UPDATE tasks SET reminded_at = ? WHERE id = ?",
                (timestamp, task_id),
            )
            await db.commit()


__all__ = ["Task", "TaskService"]

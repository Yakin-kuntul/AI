"""Behavioural tests for :mod:`src.services.scheduler`.

The tests use a fake ``TaskService`` stand-in rather than the real
aiosqlite-backed one so we can observe the ``mark_reminded`` /
``send_reminder`` ordering directly.  The goal is to lock in the
fail-closed semantics: ``mark_reminded`` must run **before** the
``send_reminder`` attempt so that a transient or permanent send failure
never causes the same task to re-fire on every subsequent tick.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import List

import pytest

from src.services.scheduler import ReminderScheduler
from src.services.tasks import Task


def _make_task(task_id: int, user_id: int = 1) -> Task:
    return Task(
        id=task_id,
        user_id=user_id,
        description=f"task-{task_id}",
        due_at=datetime(2025, 6, 4, 9, 0, tzinfo=timezone.utc),
        status="pending",
        created_at=datetime(2025, 6, 4, 8, 0, tzinfo=timezone.utc),
        reminded_at=None,
    )


class _FakeTaskService:
    """In-memory stand-in that records operations for assertions."""

    def __init__(self, initial_due: List[Task]) -> None:
        self._due = list(initial_due)
        self.marked: List[int] = []
        self.list_calls: int = 0

    async def list_due_tasks(self, before: datetime) -> List[Task]:
        self.list_calls += 1
        # Return only tasks that are still pending + unreminded.
        return [t for t in self._due if t.id not in self.marked]

    async def mark_reminded(self, task_id: int) -> None:
        self.marked.append(task_id)


async def test_dispatch_marks_reminded_then_sends() -> None:
    task = _make_task(1)
    service = _FakeTaskService([task])

    order: List[str] = []

    async def send(_user_id: int, t: Task) -> None:
        # mark_reminded must already have happened by the time send runs.
        order.append(f"send:{t.id}")

    # Track mark by wrapping the service's method.
    original_mark = service.mark_reminded

    async def tracked_mark(task_id: int) -> None:
        order.append(f"mark:{task_id}")
        await original_mark(task_id)

    service.mark_reminded = tracked_mark  # type: ignore[method-assign]

    scheduler = ReminderScheduler(service, send, poll_interval_seconds=30)
    await scheduler._tick()

    assert order == ["mark:1", "send:1"]
    assert service.marked == [1]


async def test_failing_send_still_marks_task_reminded() -> None:
    task = _make_task(42)
    service = _FakeTaskService([task])

    async def failing_send(_user_id: int, _t: Task) -> None:
        raise RuntimeError("telegram down")

    scheduler = ReminderScheduler(service, failing_send, poll_interval_seconds=30)

    # First tick: the send fails, but mark_reminded has already run.
    await scheduler._tick()
    assert service.marked == [42], (
        "mark_reminded must be called even when send_reminder raises"
    )

    # Second tick: the task must no longer appear, i.e. no re-fire loop.
    await scheduler._tick()
    assert service.marked == [42], "task must not be dispatched twice"


async def test_one_failing_task_does_not_block_siblings() -> None:
    good = _make_task(1)
    bad = _make_task(2)
    service = _FakeTaskService([bad, good])
    sent: List[int] = []

    async def send(_user_id: int, t: Task) -> None:
        if t.id == 2:
            raise RuntimeError("no")
        sent.append(t.id)

    scheduler = ReminderScheduler(service, send, poll_interval_seconds=30)
    await scheduler._tick()

    # The good task must have been delivered despite the bad one raising,
    # and both tasks must be marked so neither re-fires next tick.
    assert 1 in sent
    assert sorted(service.marked) == [1, 2]


async def test_empty_due_list_is_a_noop() -> None:
    service = _FakeTaskService([])
    calls: List[int] = []

    async def send(_user_id: int, _t: Task) -> None:
        calls.append(1)

    scheduler = ReminderScheduler(service, send, poll_interval_seconds=30)
    await scheduler._tick()

    assert calls == []
    assert service.marked == []

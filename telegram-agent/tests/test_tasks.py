"""Unit tests for :mod:`src.services.tasks`."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from src.services.tasks import TaskService


@pytest.fixture
async def service(tmp_path):
    svc = TaskService(str(tmp_path / "tasks.db"))
    await svc.init()
    return svc


async def test_add_task_returns_positive_id(service: TaskService) -> None:
    task_id = await service.add_task(
        user_id=1,
        description="buy milk",
        due_at=None,
    )
    assert isinstance(task_id, int)
    assert task_id > 0


async def test_list_tasks_filters_done_by_default(service: TaskService) -> None:
    pending_id = await service.add_task(1, "pending one", None)
    done_id = await service.add_task(1, "done one", None)
    assert await service.mark_done(done_id, 1) is True

    pending_only = await service.list_tasks(1)
    assert [t.id for t in pending_only] == [pending_id]

    all_tasks = await service.list_tasks(1, include_done=True)
    assert sorted(t.id for t in all_tasks) == sorted([pending_id, done_id])


async def test_get_task_enforces_user_isolation(service: TaskService) -> None:
    task_id = await service.add_task(1, "secret", None)
    assert await service.get_task(task_id, user_id=1) is not None
    assert await service.get_task(task_id, user_id=2) is None


async def test_mark_done_is_idempotent(service: TaskService) -> None:
    task_id = await service.add_task(1, "ship it", None)
    assert await service.mark_done(task_id, 1) is True
    # Second call returns False because the row is already done.
    assert await service.mark_done(task_id, 1) is False

    fetched = await service.get_task(task_id, 1)
    assert fetched is not None
    assert fetched.status == "done"


async def test_delete_task_removes_row(service: TaskService) -> None:
    task_id = await service.add_task(1, "obsolete", None)
    assert await service.delete_task(task_id, 1) is True
    assert await service.delete_task(task_id, 1) is False
    assert await service.get_task(task_id, 1) is None


async def test_delete_task_respects_user_isolation(service: TaskService) -> None:
    task_id = await service.add_task(1, "private", None)
    assert await service.delete_task(task_id, user_id=2) is False
    # Original owner can still see it.
    assert await service.get_task(task_id, 1) is not None


async def test_list_due_tasks_returns_past_and_unreminded(
    service: TaskService,
) -> None:
    now = datetime.now(tz=timezone.utc)
    past = now - timedelta(minutes=5)
    future = now + timedelta(hours=1)

    past_id = await service.add_task(1, "overdue", past)
    await service.add_task(1, "later", future)
    no_due_id = await service.add_task(1, "no due", None)

    due = await service.list_due_tasks(before=now)
    due_ids = [t.id for t in due]
    assert past_id in due_ids
    assert no_due_id not in due_ids
    assert all(t.description != "later" for t in due)


async def test_mark_reminded_hides_task_from_due_list(
    service: TaskService,
) -> None:
    now = datetime.now(tz=timezone.utc)
    past = now - timedelta(minutes=5)

    task_id = await service.add_task(1, "overdue", past)
    due_before = await service.list_due_tasks(before=now)
    assert task_id in [t.id for t in due_before]

    await service.mark_reminded(task_id)

    due_after = await service.list_due_tasks(before=now)
    assert task_id not in [t.id for t in due_after]

    fetched = await service.get_task(task_id, 1)
    assert fetched is not None
    assert fetched.reminded_at is not None


async def test_due_at_round_trip_is_utc(service: TaskService) -> None:
    # Pass a non-UTC, timezone-aware datetime and confirm it comes back in UTC.
    jakarta = timezone(timedelta(hours=7))
    local_dt = datetime(2025, 6, 1, 17, 30, tzinfo=jakarta)
    expected_utc = local_dt.astimezone(timezone.utc)

    task_id = await service.add_task(1, "meeting", local_dt)
    fetched = await service.get_task(task_id, 1)

    assert fetched is not None
    assert fetched.due_at == expected_utc
    assert fetched.due_at.tzinfo is not None

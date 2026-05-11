"""Background reminder scheduler built on top of APScheduler.

The scheduler polls :meth:`TaskService.list_due_tasks` on a fixed interval
and dispatches each due task to an async ``send_reminder`` callable.  Any
exception raised while processing a single task is logged but never
propagates, so one bad task cannot kill the polling loop.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Awaitable, Callable

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from .tasks import Task, TaskService


logger = logging.getLogger(__name__)


SendReminder = Callable[[int, Task], Awaitable[None]]


class ReminderScheduler:
    """Periodic dispatcher that sends reminders for due tasks."""

    def __init__(
        self,
        task_service: TaskService,
        send_reminder: SendReminder,
        poll_interval_seconds: int = 30,
    ) -> None:
        if poll_interval_seconds <= 0:
            raise ValueError("poll_interval_seconds must be positive")
        self._task_service = task_service
        self._send_reminder = send_reminder
        self._poll_interval = poll_interval_seconds
        self._scheduler = AsyncIOScheduler(timezone="UTC")
        self._started = False

    # ------------------------------------------------------------------ API

    def start(self) -> None:
        """Register the periodic job and start the scheduler."""
        if self._started:
            return
        self._scheduler.add_job(
            self._tick,
            trigger="interval",
            seconds=self._poll_interval,
            id="reminder-tick",
            replace_existing=True,
            max_instances=1,
            coalesce=True,
        )
        self._scheduler.start()
        self._started = True

    def shutdown(self) -> None:
        """Stop the scheduler if it is running."""
        if not self._started:
            return
        try:
            self._scheduler.shutdown(wait=False)
        except Exception:  # noqa: BLE001
            logger.exception("Failed to shut down reminder scheduler cleanly")
        finally:
            self._started = False

    # ---------------------------------------------------------------- internals

    async def _tick(self) -> None:
        """Fetch due tasks and dispatch reminders. Errors are swallowed."""
        try:
            due = await self._task_service.list_due_tasks(
                datetime.now(timezone.utc)
            )
        except Exception:  # noqa: BLE001
            logger.exception("Failed to query due tasks")
            return

        for task in due:
            try:
                await self._send_reminder(task.user_id, task)
                await self._task_service.mark_reminded(task.id)
            except Exception:  # noqa: BLE001
                logger.exception(
                    "Failed to dispatch reminder for task id=%s", task.id
                )


__all__ = ["ReminderScheduler", "SendReminder"]

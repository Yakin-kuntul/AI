"""Telegram agent entry point.

Wires together configuration, the SQLite-backed task service, the OpenAI
chat service, the reminder scheduler, and all Telegram handlers, then
runs the bot via ``Application.run_polling``.

Startup and shutdown work are done inside ``post_init`` / ``post_shutdown``
hooks so that we let python-telegram-bot v20 manage its own event loop.
"""

from __future__ import annotations

import logging

from telegram.ext import (
    Application,
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    filters,
)

from .config import get_config
from .db import init_db
from .handlers.chat import chat_handler
from .handlers.commands import (
    addtask_handler,
    clear_handler,
    deltask_handler,
    donetask_handler,
    help_handler,
    listtasks_handler,
    start_handler,
)
from .services.ai import AIService
from .services.scheduler import ReminderScheduler
from .services.tasks import Task, TaskService


logger = logging.getLogger(__name__)


async def on_startup(application: Application) -> None:
    """Initialise the database, services, and reminder scheduler."""
    config = application.bot_data.get("config") or get_config()
    application.bot_data["config"] = config

    await init_db(config.database_path)

    task_service = TaskService(config.database_path)
    ai_service = AIService(
        api_key=config.openai_api_key,
        model=config.openai_model,
    )
    application.bot_data["task_service"] = task_service
    application.bot_data["ai_service"] = ai_service

    async def send_reminder(user_id: int, task: Task) -> None:
        text = f"Pengingat: {task.description}"
        if task.due_at is not None:
            local = task.due_at.astimezone(config.timezone)
            zone_label = local.tzname() or "UTC"
            text += "\nJatuh tempo: " + local.strftime("%Y-%m-%d %H:%M ") + zone_label
        await application.bot.send_message(chat_id=user_id, text=text)

    scheduler = ReminderScheduler(task_service, send_reminder)
    application.bot_data["scheduler"] = scheduler
    scheduler.start()
    logger.info("Telegram agent siap menerima pesan.")


async def on_shutdown(application: Application) -> None:
    """Stop the reminder scheduler cleanly."""
    scheduler: ReminderScheduler | None = application.bot_data.get("scheduler")
    if scheduler is not None:
        scheduler.shutdown()


def _build_application() -> Application:
    config = get_config()
    application = (
        ApplicationBuilder()
        .token(config.telegram_bot_token)
        .post_init(on_startup)
        .post_shutdown(on_shutdown)
        .build()
    )
    application.bot_data["config"] = config

    application.add_handler(CommandHandler("start", start_handler))
    application.add_handler(CommandHandler("help", help_handler))
    application.add_handler(CommandHandler("addtask", addtask_handler))
    application.add_handler(CommandHandler("listtasks", listtasks_handler))
    application.add_handler(CommandHandler("donetask", donetask_handler))
    application.add_handler(CommandHandler("deltask", deltask_handler))
    application.add_handler(CommandHandler("clear", clear_handler))

    application.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, chat_handler)
    )

    return application


def main() -> None:
    """Run the Telegram agent until interrupted."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    application = _build_application()
    # PTB v20 manages its own asyncio loop inside run_polling.
    application.run_polling()


__all__ = ["main", "on_startup", "on_shutdown"]


if __name__ == "__main__":
    main()

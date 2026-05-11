"""Telegram command handlers (python-telegram-bot v20).

Every handler is async, reads the shared ``TaskService`` / ``AIService``
from ``context.application.bot_data``, and replies in Indonesian.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from telegram import Update
from telegram.ext import ContextTypes

from ..services.ai import AIService
from ..services.parser import parse_task_input
from ..services.tasks import Task, TaskService


WELCOME_TEXT = (
    "Halo! Aku asisten AI sekaligus manajer tugas kamu.\n"
    "\n"
    "Kirim pesan biasa untuk ngobrol, atau pakai perintah berikut:\n"
    "/addtask <deskripsi> - tambah task baru (boleh sertakan waktu)\n"
    "/listtasks - lihat daftar task yang masih aktif\n"
    "/donetask <id> - tandai task selesai\n"
    "/deltask <id> - hapus task\n"
    "/clear - hapus riwayat percakapan AI\n"
    "/help - tampilkan bantuan ini"
)


# ---------------------------------------------------------------------------
# Helpers


def _get_task_service(context: ContextTypes.DEFAULT_TYPE) -> TaskService:
    service = context.application.bot_data.get("task_service")
    if service is None:
        raise RuntimeError("TaskService belum dikonfigurasi di bot_data")
    return service


def _get_ai_service(context: ContextTypes.DEFAULT_TYPE) -> AIService:
    service = context.application.bot_data.get("ai_service")
    if service is None:
        raise RuntimeError("AIService belum dikonfigurasi di bot_data")
    return service


def _format_due(due_at: Optional[datetime]) -> str:
    """Format a UTC ``due_at`` into a short human-friendly Indonesian string."""
    if due_at is None:
        return "tanpa jatuh tempo"
    if due_at.tzinfo is None:
        due_at = due_at.replace(tzinfo=timezone.utc)
    # Show in UTC with an explicit marker so users know the timezone.
    return due_at.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


async def _reply(update: Update, text: str) -> None:
    """Reply to the incoming message, tolerating updates without one."""
    if update.message is not None:
        await update.message.reply_text(text)
    elif update.effective_chat is not None:
        await update.effective_chat.send_message(text)


# ---------------------------------------------------------------------------
# Handlers


async def start_handler(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    await _reply(update, WELCOME_TEXT)


async def help_handler(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    await _reply(update, WELCOME_TEXT)


async def addtask_handler(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    user = update.effective_user
    if user is None:
        return

    raw = " ".join(context.args or []).strip()
    if not raw:
        await _reply(
            update,
            "Gunakan: /addtask <deskripsi>\n"
            "Contoh: /addtask beli kopi besok jam 5 sore",
        )
        return

    description, due_at = parse_task_input(
        raw, now=datetime.now(timezone.utc)
    )
    if not description:
        await _reply(
            update,
            "Deskripsi task tidak boleh kosong.\n"
            "Gunakan: /addtask <deskripsi>",
        )
        return

    task_service = _get_task_service(context)
    task_id = await task_service.add_task(user.id, description, due_at)

    if due_at is not None:
        message = (
            f"Task #{task_id} tersimpan: {description}\n"
            f"Jatuh tempo: {_format_due(due_at)}"
        )
    else:
        message = f"Task #{task_id} tersimpan: {description}"
    await _reply(update, message)


async def listtasks_handler(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    user = update.effective_user
    if user is None:
        return

    task_service = _get_task_service(context)
    tasks: list[Task] = await task_service.list_tasks(user.id)

    if not tasks:
        await _reply(update, "Belum ada task.")
        return

    lines = ["Daftar task kamu:"]
    for index, task in enumerate(tasks, start=1):
        lines.append(
            f"{index}. [#{task.id}] {task.description} "
            f"(jatuh tempo: {_format_due(task.due_at)})"
        )
    await _reply(update, "\n".join(lines))


def _parse_task_id(args: Optional[list[str]]) -> Optional[int]:
    if not args:
        return None
    try:
        return int(args[0])
    except (TypeError, ValueError):
        return None


async def donetask_handler(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    user = update.effective_user
    if user is None:
        return

    task_id = _parse_task_id(context.args)
    if task_id is None:
        await _reply(update, "Gunakan: /donetask <id>")
        return

    task_service = _get_task_service(context)
    ok = await task_service.mark_done(task_id, user.id)
    if ok:
        await _reply(update, f"Task #{task_id} ditandai selesai.")
    else:
        await _reply(update, "Task tidak ditemukan.")


async def deltask_handler(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    user = update.effective_user
    if user is None:
        return

    task_id = _parse_task_id(context.args)
    if task_id is None:
        await _reply(update, "Gunakan: /deltask <id>")
        return

    task_service = _get_task_service(context)
    ok = await task_service.delete_task(task_id, user.id)
    if ok:
        await _reply(update, f"Task #{task_id} dihapus.")
    else:
        await _reply(update, "Task tidak ditemukan.")


async def clear_handler(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    user = update.effective_user
    if user is None:
        return

    ai_service = _get_ai_service(context)
    ai_service.clear(user.id)
    await _reply(update, "Riwayat percakapan AI sudah dihapus.")


__all__ = [
    "start_handler",
    "help_handler",
    "addtask_handler",
    "listtasks_handler",
    "donetask_handler",
    "deltask_handler",
    "clear_handler",
    "WELCOME_TEXT",
]

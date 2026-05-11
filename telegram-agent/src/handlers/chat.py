"""Plain-text chat handler that routes user messages to the AI service."""

from __future__ import annotations

from telegram import Update
from telegram.constants import ChatAction
from telegram.ext import ContextTypes

from ..services.ai import AIService


def _get_ai_service(context: ContextTypes.DEFAULT_TYPE) -> AIService:
    service = context.application.bot_data.get("ai_service")
    if service is None:
        raise RuntimeError("AIService belum dikonfigurasi di bot_data")
    return service


async def chat_handler(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    """Send any non-command text message to the AI service."""
    message = update.message
    if message is None or not message.text:
        return
    text = message.text.strip()
    if not text or text.startswith("/"):
        return

    user = update.effective_user
    if user is None:
        return

    ai_service = _get_ai_service(context)

    try:
        await message.chat.send_action(ChatAction.TYPING)
    except Exception:  # noqa: BLE001 - typing indicator is best-effort
        pass

    reply = await ai_service.chat(user.id, text)
    await message.reply_text(reply)


__all__ = ["chat_handler"]

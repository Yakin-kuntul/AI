"""OpenAI-backed chat service with per-user conversation history.

The service keeps an in-memory ``dict`` mapping a Telegram ``user_id`` to a
list of chat-completions messages.  Each call to :meth:`AIService.chat`
appends the user message, sends the trimmed history (prefixed with a
system prompt) to OpenAI, appends the assistant reply, and returns the
reply text.

Failures from the OpenAI client are caught and turned into a friendly
Indonesian error message so that Telegram handlers never crash on
transient upstream errors.
"""

from __future__ import annotations

import logging
from typing import Dict, List

from openai import AsyncOpenAI


logger = logging.getLogger(__name__)


SYSTEM_PROMPT = (
    "Kamu adalah asisten AI yang ramah dan juga manajer tugas. "
    "Jawab dalam Bahasa Indonesia yang santai namun sopan. "
    "Kamu bisa mengobrol, menjawab pertanyaan, dan membantu pengguna "
    "mengelola daftar tugas mereka. Jika pengguna terlihat ingin "
    "menambah, melihat, menyelesaikan, atau menghapus tugas, "
    "ingatkan mereka untuk memakai perintah /addtask, /listtasks, "
    "/donetask, atau /deltask. Jawaban singkat dan jelas lebih baik."
)

FRIENDLY_ERROR = (
    "Maaf, aku lagi ada kendala menghubungi layanan AI. "
    "Coba lagi beberapa saat lagi ya."
)


class AIService:
    """Thin wrapper around ``openai.AsyncOpenAI`` with per-user memory."""

    def __init__(
        self,
        api_key: str,
        model: str,
        max_history_per_user: int = 10,
    ) -> None:
        if max_history_per_user < 1:
            raise ValueError("max_history_per_user must be >= 1")
        self._client = AsyncOpenAI(api_key=api_key)
        self._model = model
        self._max_history = max_history_per_user
        self._history: Dict[int, List[dict]] = {}

    # ------------------------------------------------------------------ API

    async def chat(self, user_id: int, user_message: str) -> str:
        """Send ``user_message`` to OpenAI and return the assistant reply."""
        history = self._history.setdefault(user_id, [])
        history.append({"role": "user", "content": user_message})

        messages = [{"role": "system", "content": SYSTEM_PROMPT}, *history]

        try:
            response = await self._client.chat.completions.create(
                model=self._model,
                messages=messages,
            )
            reply = (response.choices[0].message.content or "").strip()
            if not reply:
                reply = "(jawaban kosong dari AI)"
        except Exception:  # noqa: BLE001 - must not propagate to handlers
            logger.exception("OpenAI chat.completions.create failed")
            # Roll back the user message we just appended so a retry starts clean.
            history.pop()
            return FRIENDLY_ERROR

        history.append({"role": "assistant", "content": reply})
        self._trim(user_id)
        return reply

    def clear(self, user_id: int) -> None:
        """Drop any stored conversation history for ``user_id``."""
        self._history.pop(user_id, None)

    # ---------------------------------------------------------------- helpers

    def _trim(self, user_id: int) -> None:
        """Keep at most ``max_history_per_user * 2`` messages for the user.

        The trim always removes an even number of messages from the head so
        the surviving history keeps the ``user / assistant / user / ...``
        ordering.  Without the round-to-two step an earlier odd trim can
        drift the boundary and leave an ``assistant`` entry at ``history[0]``
        on subsequent requests, which weakens the model's grounding.
        """
        limit = self._max_history * 2
        history = self._history.get(user_id)
        if history is None:
            return
        overflow = len(history) - limit
        if overflow <= 0:
            return
        # Round overflow up to the next even number so we cut user/assistant
        # pairs instead of splitting one.
        if overflow % 2 == 1:
            overflow += 1
        del history[:overflow]


__all__ = ["AIService", "SYSTEM_PROMPT", "FRIENDLY_ERROR"]

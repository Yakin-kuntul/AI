"""Behavioural tests for :mod:`src.services.ai`.

The OpenAI client is never invoked over the network; we monkeypatch the
``_client.chat.completions.create`` attribute on an ``AIService`` instance
with an async stub so the tests stay offline and deterministic.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import List

import pytest

from src.services.ai import AIService, FRIENDLY_ERROR


def _make_response(text: str) -> SimpleNamespace:
    """Shape-compatible stand-in for an OpenAI ChatCompletion response."""
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=text))]
    )


def _install_stub(service: AIService, replies: List[str]) -> SimpleNamespace:
    """Replace ``service._client.chat.completions.create`` with a counting stub."""
    call_log: List[dict] = []
    reply_iter = iter(replies)

    async def _fake_create(**kwargs):
        call_log.append(kwargs)
        try:
            text = next(reply_iter)
        except StopIteration:  # pragma: no cover - defensive
            text = "default"
        return _make_response(text)

    service._client = SimpleNamespace(  # type: ignore[attr-defined]
        chat=SimpleNamespace(
            completions=SimpleNamespace(create=_fake_create)
        )
    )
    return SimpleNamespace(calls=call_log)


async def test_chat_appends_user_and_assistant_messages() -> None:
    service = AIService(api_key="x", model="gpt-test", max_history_per_user=5)
    _install_stub(service, ["halo balik"])

    reply = await service.chat(user_id=1, user_message="halo")

    assert reply == "halo balik"
    history = service._history[1]  # type: ignore[attr-defined]
    assert [m["role"] for m in history] == ["user", "assistant"]
    assert history[0]["content"] == "halo"
    assert history[1]["content"] == "halo balik"


async def test_trim_keeps_user_at_head_of_history() -> None:
    # Small budget so a trim definitely fires.
    service = AIService(api_key="x", model="gpt-test", max_history_per_user=2)
    # Enough replies to make the history grow past max_history_per_user*2.
    _install_stub(service, [f"reply-{i}" for i in range(10)])

    # After 4 calls we have 8 messages; limit is 4, so 4 get trimmed.
    for i in range(4):
        await service.chat(user_id=42, user_message=f"msg-{i}")

    history = service._history[42]  # type: ignore[attr-defined]
    # Trim must keep the cap.
    assert len(history) <= 2 * 2
    # Head must remain a user message so pairs stay intact.
    assert history[0]["role"] == "user", history
    # The assistant reply for the earliest surviving user turn must be present.
    assert history[1]["role"] == "assistant"


async def test_chat_returns_friendly_error_on_openai_failure() -> None:
    service = AIService(api_key="x", model="gpt-test", max_history_per_user=3)

    async def _boom(**_kwargs):
        raise RuntimeError("openai down")

    service._client = SimpleNamespace(  # type: ignore[attr-defined]
        chat=SimpleNamespace(
            completions=SimpleNamespace(create=_boom)
        )
    )

    reply = await service.chat(user_id=7, user_message="hai")
    assert reply == FRIENDLY_ERROR
    # The failed user message must be rolled back so the next retry starts clean.
    assert service._history.get(7, []) == []  # type: ignore[attr-defined]


async def test_clear_drops_history_for_user() -> None:
    service = AIService(api_key="x", model="gpt-test", max_history_per_user=3)
    _install_stub(service, ["ok"])

    await service.chat(user_id=99, user_message="hi")
    assert 99 in service._history  # type: ignore[attr-defined]

    service.clear(99)
    assert 99 not in service._history  # type: ignore[attr-defined]


async def test_empty_reply_is_replaced_with_placeholder() -> None:
    service = AIService(api_key="x", model="gpt-test", max_history_per_user=3)
    _install_stub(service, [""])

    reply = await service.chat(user_id=1, user_message="hai")
    assert reply == "(jawaban kosong dari AI)"

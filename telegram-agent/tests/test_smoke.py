"""Import-only smoke tests.

These tests guarantee that the public surface of the Telegram agent can
be imported without touching the network.  They catch syntax regressions
and missing/renamed public attributes early.
"""

from __future__ import annotations

import importlib


def test_public_surface(monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "x")
    monkeypatch.setenv("OPENAI_API_KEY", "y")

    main = importlib.import_module("src.main")
    commands = importlib.import_module("src.handlers.commands")
    chat = importlib.import_module("src.handlers.chat")
    ai = importlib.import_module("src.services.ai")
    scheduler = importlib.import_module("src.services.scheduler")

    # Entry point.
    assert callable(getattr(main, "main"))

    # Command handlers.
    for name in (
        "start_handler",
        "help_handler",
        "addtask_handler",
        "listtasks_handler",
        "donetask_handler",
        "deltask_handler",
        "clear_handler",
    ):
        assert callable(getattr(commands, name)), name

    # Chat handler.
    assert callable(getattr(chat, "chat_handler"))

    # Services.
    assert isinstance(getattr(ai, "AIService"), type)
    assert isinstance(getattr(scheduler, "ReminderScheduler"), type)

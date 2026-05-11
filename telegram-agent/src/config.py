"""Application configuration loader.

Environment variables are read lazily via :func:`get_config` so that test
modules can import ``src.config`` (and anything that depends on it) without
having a fully populated ``.env``.  Required keys are only enforced when
:func:`get_config` is actually called.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover - python-dotenv is a hard dependency in prod
    def load_dotenv(*_args, **_kwargs) -> bool:  # type: ignore[no-redef]
        return False


def _load_env_best_effort() -> None:
    """Load a ``.env`` file walking up from the current working directory.

    We do not raise if nothing is found: unit tests and tooling may import
    this module without a ``.env`` present.
    """
    # First try the default resolution (cwd and parents).
    load_dotenv()

    # Also try the telegram-agent/ project root relative to this file so that
    # the bot works regardless of where the process is launched from.
    project_root = Path(__file__).resolve().parent.parent
    env_path = project_root / ".env"
    if env_path.is_file():
        load_dotenv(env_path, override=False)


_load_env_best_effort()


DEFAULT_OPENAI_MODEL = "gpt-4o-mini"
DEFAULT_DATABASE_PATH = "tasks.db"
DEFAULT_TIMEZONE = "Asia/Jakarta"


@dataclass(frozen=True)
class Config:
    """Runtime configuration for the Telegram agent."""

    telegram_bot_token: str
    openai_api_key: str
    openai_model: str = DEFAULT_OPENAI_MODEL
    database_path: str = DEFAULT_DATABASE_PATH
    timezone_name: str = DEFAULT_TIMEZONE
    timezone: ZoneInfo = field(
        default_factory=lambda: ZoneInfo(DEFAULT_TIMEZONE)
    )


def get_config() -> Config:
    """Read required environment variables and return a populated :class:`Config`.

    Raises:
        RuntimeError: if ``TELEGRAM_BOT_TOKEN`` or ``OPENAI_API_KEY`` is missing,
            or if ``DEFAULT_TIMEZONE`` names an unknown IANA zone.
    """
    telegram_bot_token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    openai_api_key = os.environ.get("OPENAI_API_KEY", "").strip()

    missing = [
        name
        for name, value in (
            ("TELEGRAM_BOT_TOKEN", telegram_bot_token),
            ("OPENAI_API_KEY", openai_api_key),
        )
        if not value
    ]
    if missing:
        raise RuntimeError(
            "Missing required environment variables: "
            + ", ".join(missing)
            + ". Copy .env.example to .env and fill in the values."
        )

    openai_model = os.environ.get("OPENAI_MODEL", "").strip() or DEFAULT_OPENAI_MODEL
    database_path = os.environ.get("DATABASE_PATH", "").strip() or DEFAULT_DATABASE_PATH

    timezone_name = (
        os.environ.get("DEFAULT_TIMEZONE", "").strip() or DEFAULT_TIMEZONE
    )
    try:
        tz = ZoneInfo(timezone_name)
    except ZoneInfoNotFoundError as exc:
        raise RuntimeError(
            f"DEFAULT_TIMEZONE='{timezone_name}' is not a valid IANA timezone. "
            "Use something like 'Asia/Jakarta' or 'UTC'."
        ) from exc

    return Config(
        telegram_bot_token=telegram_bot_token,
        openai_api_key=openai_api_key,
        openai_model=openai_model,
        database_path=database_path,
        timezone_name=timezone_name,
        timezone=tz,
    )

"""Natural-language time parser for /addtask input.

The parser accepts Indonesian and English relative phrases as well as a few
explicit formats, and returns ``(description, due_utc_or_none)``.  All
returned datetimes are timezone-aware UTC.  If no time expression is found,
``(description, None)`` is returned.
"""

from __future__ import annotations

import re
from datetime import datetime, time, timedelta, timezone, tzinfo
from typing import Optional, Tuple

from dateutil import parser as dateutil_parser


# ---------------------------------------------------------------------------
# Helpers

_WEEKDAYS = {
    # English
    "monday": 0, "mon": 0,
    "tuesday": 1, "tue": 1, "tues": 1,
    "wednesday": 2, "wed": 2,
    "thursday": 3, "thu": 3, "thur": 3, "thurs": 3,
    "friday": 4, "fri": 4,
    "saturday": 5, "sat": 5,
    "sunday": 6, "sun": 6,
    # Indonesian
    "senin": 0,
    "selasa": 1,
    "rabu": 2,
    "kamis": 3,
    "jumat": 4, "jum'at": 4,
    "sabtu": 5,
    "minggu": 6, "ahad": 6,
}

_UNIT_SECONDS = {
    # English
    "minute": 60, "minutes": 60, "min": 60, "mins": 60, "m": 60,
    "hour": 3600, "hours": 3600, "hr": 3600, "hrs": 3600, "h": 3600,
    "day": 86400, "days": 86400, "d": 86400,
    # Indonesian
    "menit": 60,
    "jam": 3600,
    "hari": 86400,
}

# Indonesian time-of-day modifiers (applied to hour values 1-12).
_ID_PERIODS = {
    "pagi": "am",       # morning
    "siang": "pm",      # midday, treat as pm
    "sore": "pm",       # afternoon/evening
    "malam": "pm",      # night
    "subuh": "am",      # dawn
}


def _now_in(tz: tzinfo) -> datetime:
    return datetime.now(tz=tz)


def _to_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        raise ValueError("datetime must be timezone-aware before converting to UTC")
    return dt.astimezone(timezone.utc)


def _apply_period(hour: int, period: Optional[str]) -> int:
    """Convert a 12-hour ``hour`` value to 24-hour using ``period`` (am/pm)."""
    if period is None:
        return hour
    period = period.lower()
    if period == "am":
        return 0 if hour == 12 else hour
    if period == "pm":
        return hour if hour == 12 else hour + 12
    return hour


# Trailing filler particles that users tend to drop at the end of a phrase.
# Stripping them lets the end-anchored matchers still succeed on inputs like
# "panggil ibu dalam 2 jam nanti" or "besok jam 5 sore banget".
_TRAILING_FILLER = {
    "nanti",
    "banget",
    "bgt",
    "ya",
    "yaa",
    "dong",
    "deh",
    "kok",
    "sih",
}

_FILLER_RE = re.compile(
    r"(?:\s+(?:"
    + "|".join(re.escape(w) for w in _TRAILING_FILLER)
    + r"))+\s*[.!?]*\s*$",
    re.IGNORECASE,
)


def _strip_trailing_filler(text: str) -> str:
    """Remove one or more trailing filler particles from ``text``."""
    # Iterate in case a user chains particles (e.g. "... ya dong").
    prev = None
    current = text
    while prev != current:
        prev = current
        current = _FILLER_RE.sub("", current).rstrip(" .,;!?")
    return current


def _clean(text: str) -> str:
    # Collapse runs of whitespace and trim.
    return re.sub(r"\s+", " ", text).strip(" \t\n.,;")


# ---------------------------------------------------------------------------
# Individual matchers.  Each returns ``(description, due_local)`` or ``None``.

_TIME_WORD = r"(?:jam|pukul|at|@)"
_HOUR_MIN = r"(?P<hour>\d{1,2})(?:[:.](?P<minute>\d{2}))?"
_AM_PM = r"(?P<ampm>am|pm|AM|PM|a\.m\.|p\.m\.)"
_ID_PERIOD = r"(?P<idperiod>pagi|siang|sore|malam|subuh)"


def _match_iso_datetime(text: str, tz: tzinfo) -> Optional[Tuple[str, datetime]]:
    """Match an explicit ``YYYY-MM-DD HH:MM`` (optionally with seconds / T)."""
    pattern = re.compile(
        r"(?P<dt>\d{4}-\d{2}-\d{2}[ T]\d{1,2}:\d{2}(?::\d{2})?)\s*$"
    )
    m = pattern.search(text)
    if not m:
        return None
    raw = m.group("dt")
    try:
        parsed = dateutil_parser.parse(raw)
    except (ValueError, OverflowError):
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=tz)
    description = _clean(text[: m.start()])
    return description, parsed


def _match_in_duration(
    text: str, now: datetime
) -> Optional[Tuple[str, datetime]]:
    """Match ``in 2 hours`` / ``dalam 30 menit`` / ``2 jam lagi``."""
    patterns = [
        re.compile(
            r"\b(?:in|dalam)\s+(?P<num>\d+)\s+(?P<unit>[a-zA-Z]+)\s*$",
            re.IGNORECASE,
        ),
        re.compile(
            r"\b(?P<num>\d+)\s+(?P<unit>[a-zA-Z]+)\s+lagi\s*$",
            re.IGNORECASE,
        ),
    ]
    for pattern in patterns:
        m = pattern.search(text)
        if not m:
            continue
        unit = m.group("unit").lower()
        seconds = _UNIT_SECONDS.get(unit)
        if seconds is None:
            continue
        delta = timedelta(seconds=int(m.group("num")) * seconds)
        description = _clean(text[: m.start()])
        return description, now + delta
    return None


def _parse_hour_minute(
    hour_str: str,
    minute_str: Optional[str],
    ampm: Optional[str],
    id_period: Optional[str],
) -> Optional[time]:
    try:
        hour = int(hour_str)
    except ValueError:
        return None
    minute = int(minute_str) if minute_str else 0

    if ampm:
        period = "am" if ampm.lower().startswith("a") else "pm"
        hour = _apply_period(hour, period)
    elif id_period:
        mapped = _ID_PERIODS.get(id_period.lower())
        # "siang" spans roughly 11:00-14:00 in Indonesian usage; at hour 11
        # it still means the late morning hour, not 23:00.
        if id_period.lower() == "siang" and hour == 11:
            pass  # keep 11:00 as-is
        elif mapped == "pm" and 1 <= hour <= 11:
            hour += 12
        elif mapped == "am" and hour == 12:
            hour = 0

    if not (0 <= hour <= 23) or not (0 <= minute <= 59):
        return None
    return time(hour=hour, minute=minute)


def _match_relative_day(
    text: str, now: datetime
) -> Optional[Tuple[str, datetime]]:
    """Match ``tomorrow 5pm`` / ``besok jam 5 sore`` / ``today 9am``."""
    day_words = r"(?:tomorrow|today|tonight|besok|hari\s+ini|nanti\s+malam|malam\s+ini)"
    pattern = re.compile(
        rf"\b(?P<day>{day_words})"
        rf"(?:\s+{_TIME_WORD})?"
        rf"\s+{_HOUR_MIN}"
        rf"(?:\s*{_AM_PM}|\s+{_ID_PERIOD})?"
        r"\s*$",
        re.IGNORECASE,
    )
    m = pattern.search(text)
    if not m:
        return None

    tod = _parse_hour_minute(
        m.group("hour"), m.group("minute"), m.group("ampm"), m.group("idperiod")
    )
    if tod is None:
        return None

    day_word = m.group("day").lower().replace("  ", " ")
    base_date = now.date()
    if day_word in {"tomorrow", "besok"}:
        base_date = base_date + timedelta(days=1)
    elif day_word in {"tonight", "nanti malam", "malam ini"}:
        # Keep today's date - caller requested a time later today.
        base_date = base_date

    due_local = datetime.combine(base_date, tod, tzinfo=now.tzinfo)
    description = _clean(text[: m.start()])
    return description, due_local


def _match_weekday(
    text: str, now: datetime
) -> Optional[Tuple[str, datetime]]:
    """Match ``monday 10am`` / ``senin jam 10`` / ``next friday 9pm``."""
    weekday_alt = "|".join(sorted(_WEEKDAYS.keys(), key=len, reverse=True))
    pattern = re.compile(
        rf"\b(?:next\s+)?(?P<weekday>{weekday_alt})"
        rf"(?:\s+{_TIME_WORD})?"
        rf"\s+{_HOUR_MIN}"
        rf"(?:\s*{_AM_PM}|\s+{_ID_PERIOD})?"
        r"\s*$",
        re.IGNORECASE,
    )
    m = pattern.search(text)
    if not m:
        return None

    tod = _parse_hour_minute(
        m.group("hour"), m.group("minute"), m.group("ampm"), m.group("idperiod")
    )
    if tod is None:
        return None

    target_weekday = _WEEKDAYS[m.group("weekday").lower()]
    today_weekday = now.weekday()
    delta_days = (target_weekday - today_weekday) % 7
    if delta_days == 0:
        delta_days = 7  # "monday" on a Monday means next Monday
    due_date = now.date() + timedelta(days=delta_days)
    due_local = datetime.combine(due_date, tod, tzinfo=now.tzinfo)
    description = _clean(text[: m.start()])
    return description, due_local


def _match_time_today(
    text: str, now: datetime
) -> Optional[Tuple[str, datetime]]:
    """Match trailing ``HH:MM`` (with optional ``jam``/``at``) meaning today."""
    pattern = re.compile(
        rf"\b{_TIME_WORD}\s+{_HOUR_MIN}"
        rf"(?:\s*{_AM_PM}|\s+{_ID_PERIOD})?"
        r"\s*$",
        re.IGNORECASE,
    )
    m = pattern.search(text)
    if not m:
        return None

    tod = _parse_hour_minute(
        m.group("hour"), m.group("minute"), m.group("ampm"), m.group("idperiod")
    )
    if tod is None:
        return None

    due_local = datetime.combine(now.date(), tod, tzinfo=now.tzinfo)
    if due_local <= now:
        due_local = due_local + timedelta(days=1)
    description = _clean(text[: m.start()])
    return description, due_local


# ---------------------------------------------------------------------------
# Public API

def parse_task_input(
    text: str,
    *,
    now: Optional[datetime] = None,
    tz: Optional[tzinfo] = None,
) -> Tuple[str, Optional[datetime]]:
    """Split ``text`` into a task description and an optional UTC datetime.

    Args:
        text: Raw task input (typically the arguments after ``/addtask``).
        now: Reference ``datetime`` for relative expressions.  Defaults to
            :func:`datetime.now` in ``tz``.  Must be timezone-aware if provided.
        tz: Timezone used to interpret relative phrases.  Defaults to UTC.

    Returns:
        ``(description, due_utc)`` where ``due_utc`` is a timezone-aware UTC
        datetime, or ``None`` if no time expression could be detected.  An
        empty or whitespace-only ``text`` yields ``('', None)``.
    """
    if text is None or not text.strip():
        return "", None

    local_tz: tzinfo = tz if tz is not None else timezone.utc
    if now is None:
        reference = _now_in(local_tz)
    else:
        if now.tzinfo is None:
            reference = now.replace(tzinfo=local_tz)
        else:
            reference = now.astimezone(local_tz)

    cleaned = _clean(text)
    if not cleaned:
        return "", None

    # Strip common trailing filler particles so end-anchored matchers fire on
    # inputs like "panggil ibu dalam 2 jam nanti" or "besok jam 5 sore banget".
    search_text = _strip_trailing_filler(cleaned)
    if not search_text:
        return cleaned, None

    # Try matchers in order - the first match wins.
    matchers = (
        _match_iso_datetime,
        _match_in_duration,
        _match_relative_day,
        _match_weekday,
        _match_time_today,
    )
    for matcher in matchers:
        if matcher is _match_iso_datetime:
            result = matcher(search_text, local_tz)  # type: ignore[arg-type]
        else:
            result = matcher(search_text, reference)  # type: ignore[arg-type]
        if result is None:
            continue
        description, due_local = result
        if due_local.tzinfo is None:
            due_local = due_local.replace(tzinfo=local_tz)
        return description, _to_utc(due_local)

    return cleaned, None


__all__ = ["parse_task_input"]

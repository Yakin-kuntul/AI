"""Unit tests for :mod:`src.services.parser`."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from src.services.parser import parse_task_input


# Use a fixed Wednesday so weekday math is deterministic.
NOW = datetime(2025, 6, 4, 10, 0, tzinfo=timezone.utc)


def test_indonesian_besok_jam_sore() -> None:
    description, due = parse_task_input(
        "beli kopi besok jam 5 sore", now=NOW, tz=timezone.utc
    )
    assert description == "beli kopi"
    assert due == datetime(2025, 6, 5, 17, 0, tzinfo=timezone.utc)


def test_english_tomorrow_5pm() -> None:
    description, due = parse_task_input(
        "buy groceries tomorrow 5pm", now=NOW, tz=timezone.utc
    )
    assert description == "buy groceries"
    assert due == datetime(2025, 6, 5, 17, 0, tzinfo=timezone.utc)


def test_indonesian_dalam_2_jam() -> None:
    description, due = parse_task_input(
        "panggil ibu dalam 2 jam", now=NOW, tz=timezone.utc
    )
    assert description == "panggil ibu"
    assert due == NOW + timedelta(hours=2)


def test_english_in_30_minutes() -> None:
    description, due = parse_task_input(
        "call mom in 30 minutes", now=NOW, tz=timezone.utc
    )
    assert description == "call mom"
    assert due == NOW + timedelta(minutes=30)


def test_explicit_iso_datetime() -> None:
    description, due = parse_task_input(
        "meeting 2025-12-25 09:30", now=NOW, tz=timezone.utc
    )
    assert description == "meeting"
    assert due == datetime(2025, 12, 25, 9, 30, tzinfo=timezone.utc)


def test_plain_task_has_no_due() -> None:
    description, due = parse_task_input(
        "just a plain task", now=NOW, tz=timezone.utc
    )
    assert description == "just a plain task"
    assert due is None


def test_empty_input_returns_empty_description() -> None:
    assert parse_task_input("", now=NOW, tz=timezone.utc) == ("", None)
    assert parse_task_input("   \t\n", now=NOW, tz=timezone.utc) == ("", None)


def test_weekday_english_monday_10am() -> None:
    # NOW is a Wednesday, so Monday = 5 days ahead.
    description, due = parse_task_input(
        "review pr monday 10am", now=NOW, tz=timezone.utc
    )
    assert description == "review pr"
    assert due == datetime(2025, 6, 9, 10, 0, tzinfo=timezone.utc)


def test_weekday_indonesian_senin_jam_10() -> None:
    description, due = parse_task_input(
        "rapat tim senin jam 10", now=NOW, tz=timezone.utc
    )
    assert description == "rapat tim"
    assert due == datetime(2025, 6, 9, 10, 0, tzinfo=timezone.utc)


def test_today_english_time_today() -> None:
    description, due = parse_task_input(
        "standup today 9am", now=NOW, tz=timezone.utc
    )
    assert description == "standup"
    assert due == datetime(2025, 6, 4, 9, 0, tzinfo=timezone.utc)


def test_today_indonesian_hari_ini_jam_9() -> None:
    description, due = parse_task_input(
        "minum obat hari ini jam 9", now=NOW, tz=timezone.utc
    )
    assert description == "minum obat"
    # 09:00 today is earlier than NOW (10:00), parser treats "hari ini" explicitly.
    assert due == datetime(2025, 6, 4, 9, 0, tzinfo=timezone.utc)


def test_non_utc_timezone_is_converted_to_utc() -> None:
    jakarta = timezone(timedelta(hours=7))
    # Reference time: 17:00 Jakarta = 10:00 UTC.
    local_now = datetime(2025, 6, 4, 17, 0, tzinfo=jakarta)
    description, due = parse_task_input(
        "beli kopi besok jam 5 sore", now=local_now, tz=jakarta
    )
    assert description == "beli kopi"
    # Tomorrow 17:00 Jakarta = tomorrow 10:00 UTC.
    assert due == datetime(2025, 6, 5, 10, 0, tzinfo=timezone.utc)


def test_number_in_description_is_not_a_false_duration() -> None:
    # "beli 2 apel" looks superficially like "<n> <unit>" but "apel" is not a
    # time unit, and there is no "in/dalam/lagi" marker, so it must fall
    # through to the plain-text branch with no due time.
    description, due = parse_task_input(
        "beli 2 apel", now=NOW, tz=timezone.utc
    )
    assert description == "beli 2 apel"
    assert due is None


def test_weekday_without_hour_falls_back_to_no_due() -> None:
    # "hari senin" names a weekday but gives no hour, so the matcher should
    # decline and the whole phrase survives as the description.
    description, due = parse_task_input(
        "beli kopi hari senin", now=NOW, tz=timezone.utc
    )
    assert description == "beli kopi hari senin"
    assert due is None


def test_jam_11_siang_stays_at_11() -> None:
    # In Indonesian "siang" covers roughly 11:00-14:00, so "jam 11 siang"
    # means 11:00 local, not 23:00.  NOW is 10:00 so 11:00 today is still
    # in the future and the matcher keeps it on the same date.
    description, due = parse_task_input(
        "rapat jam 11 siang", now=NOW, tz=timezone.utc
    )
    assert description == "rapat"
    assert due == datetime(2025, 6, 4, 11, 0, tzinfo=timezone.utc)


def test_trailing_filler_is_stripped_for_duration() -> None:
    description, due = parse_task_input(
        "panggil ibu dalam 2 jam nanti", now=NOW, tz=timezone.utc
    )
    assert description == "panggil ibu"
    assert due == NOW + timedelta(hours=2)


def test_trailing_filler_is_stripped_for_besok() -> None:
    description, due = parse_task_input(
        "beli kopi besok jam 5 sore banget", now=NOW, tz=timezone.utc
    )
    assert description == "beli kopi"
    assert due == datetime(2025, 6, 5, 17, 0, tzinfo=timezone.utc)


def test_chained_trailing_fillers_are_stripped() -> None:
    description, due = parse_task_input(
        "panggil ibu dalam 2 jam ya dong", now=NOW, tz=timezone.utc
    )
    assert description == "panggil ibu"
    assert due == NOW + timedelta(hours=2)

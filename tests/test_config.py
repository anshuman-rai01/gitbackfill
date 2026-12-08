"""Unit tests for CLI argument parsing and config validation."""

from datetime import datetime, time, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from gitbackfill.config import parse_args
from gitbackfill.errors import ConfigError

FIXED_NOW = datetime(2025, 6, 15, 12, 0, 0, tzinfo=timezone.utc)


def _base_args(**overrides: str) -> list[str]:
    values = {
        "--repo": "/tmp/demo-repo",
        "--messages": "/tmp/messages.txt",
        "--start": "2025-01-01",
        "--end": "2025-01-05",
    }
    values.update(overrides)
    args: list[str] = []
    for flag, val in values.items():
        args.extend([flag, val])
    return args


def test_parse_defaults() -> None:
    spec, options = parse_args(_base_args(), now=FIXED_NOW)

    assert spec.start == datetime(2025, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
    assert spec.end == datetime(2025, 1, 5, 23, 59, 59, tzinfo=timezone.utc)
    assert spec.per_day == 1
    assert spec.weekdays == frozenset(range(7))
    assert spec.window_start == time(10, 0)
    assert spec.window_end == time(18, 0)

    assert options.repo_path == Path("/tmp/demo-repo")
    assert options.messages_path == Path("/tmp/messages.txt")
    assert options.dry_run is False
    assert options.push is False
    assert options.assume_yes is False


def test_parse_custom_options_and_flags() -> None:
    args = _base_args() + [
        "--tz",
        "America/New_York",
        "--weekdays",
        "mon-wed,fri",
        "--window",
        "09:30-17:45",
        "--per-day",
        "3",
        "--dry-run",
        "--push",
        "--yes",
    ]
    spec, options = parse_args(args, now=FIXED_NOW)

    ny = ZoneInfo("America/New_York")
    assert spec.start == datetime(2025, 1, 1, 0, 0, 0, tzinfo=ny)
    assert spec.end == datetime(2025, 1, 5, 23, 59, 59, tzinfo=ny)
    assert spec.per_day == 3
    assert spec.weekdays == frozenset({0, 1, 2, 4})
    assert spec.window_start == time(9, 30)
    assert spec.window_end == time(17, 45)

    assert options.dry_run is True
    assert options.push is True
    assert options.assume_yes is True


def test_parse_weekdays_list_and_range() -> None:
    spec_range, _ = parse_args(_base_args() + ["--weekdays", "mon-fri"], now=FIXED_NOW)
    assert spec_range.weekdays == frozenset({0, 1, 2, 3, 4})

    spec_list, _ = parse_args(_base_args() + ["--weekdays", "Mon,Wed,Fri"], now=FIXED_NOW)
    assert spec_list.weekdays == frozenset({0, 2, 4})


def test_rejects_start_after_end() -> None:
    args = _base_args(**{"--start": "2025-02-01", "--end": "2025-01-31"})
    with pytest.raises(ConfigError, match="must not be after"):
        parse_args(args, now=FIXED_NOW)


def test_rejects_end_in_future() -> None:
    # FIXED_NOW is 2025-06-15 12:00 UTC; --end 2025-06-15 ends at 23:59:59 UTC (in the future)
    args = _base_args(**{"--end": "2025-06-15"})
    with pytest.raises(ConfigError, match="future"):
        parse_args(args, now=FIXED_NOW)

    # Yesterday is allowed
    args_ok = _base_args(**{"--end": "2025-06-14"})
    spec, _ = parse_args(args_ok, now=FIXED_NOW)
    assert spec.end == datetime(2025, 6, 14, 23, 59, 59, tzinfo=timezone.utc)


def test_rejects_bad_per_day() -> None:
    with pytest.raises(ConfigError, match="--per-day"):
        parse_args(_base_args() + ["--per-day", "0"], now=FIXED_NOW)

    with pytest.raises(ConfigError, match="--per-day"):
        parse_args(_base_args() + ["--per-day", "-2"], now=FIXED_NOW)


@pytest.mark.parametrize(
    "window_value",
    [
        "18:00-10:00",
        "10:00-10:00",
        "10:00",
        "10:00-12:00-14:00",
        "25:00-26:00",
        "9:00-17:00",
        "10:00:00-18:00:00",
    ],
)
def test_rejects_bad_window(window_value: str) -> None:
    with pytest.raises(ConfigError, match="window"):
        parse_args(_base_args() + ["--window", window_value], now=FIXED_NOW)


@pytest.mark.parametrize(
    "weekdays_value",
    [
        "",
        "   ",
        ",",
        "mon,",
        "funday",
        "fri-mon",
        "mon-tue-wed",
    ],
)
def test_rejects_bad_or_empty_weekdays(weekdays_value: str) -> None:
    with pytest.raises(ConfigError):
        parse_args(_base_args() + ["--weekdays", weekdays_value], now=FIXED_NOW)


def test_rejects_bad_dates_and_timezone() -> None:
    with pytest.raises(ConfigError, match="YYYY-MM-DD"):
        parse_args(_base_args(**{"--start": "20250101"}), now=FIXED_NOW)

    with pytest.raises(ConfigError, match="Invalid --end"):
        parse_args(_base_args(**{"--end": "2025-02-30"}), now=FIXED_NOW)

    with pytest.raises(ConfigError, match="timezone"):
        parse_args(_base_args() + ["--tz", "Mars/Olympus_Mons"], now=FIXED_NOW)


def test_rejects_missing_required_args() -> None:
    with pytest.raises(ConfigError):
        parse_args(["--repo", "/tmp/r"], now=FIXED_NOW)


def test_rejects_naive_injected_now() -> None:
    with pytest.raises(ConfigError, match="timezone-aware"):
        parse_args(_base_args(), now=datetime(2025, 6, 15, 12, 0))

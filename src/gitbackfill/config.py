"""CLI argument parsing and validation into ScheduleSpec and RunOptions."""

import argparse
import re
from collections.abc import Sequence
from datetime import date, datetime, time, tzinfo
from pathlib import Path
from typing import NoReturn
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from gitbackfill.errors import ConfigError
from gitbackfill.models import RunOptions, ScheduleSpec

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_TIME_RE = re.compile(r"^\d{2}:\d{2}$")

_DAY_NAMES: dict[str, int] = {
    "mon": 0,
    "tue": 1,
    "wed": 2,
    "thu": 3,
    "fri": 4,
    "sat": 5,
    "sun": 6,
}
_ALL_WEEKDAYS = frozenset(range(7))


class _ConfigArgumentParser(argparse.ArgumentParser):
    """ArgumentParser that raises ConfigError instead of exiting on parse failures."""

    def error(self, message: str) -> NoReturn:
        raise ConfigError(message)


def _parse_date(value: str, flag_name: str) -> date:
    if not _DATE_RE.fullmatch(value):
        raise ConfigError(f"{flag_name} must be in YYYY-MM-DD format, got '{value}'")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ConfigError(f"Invalid {flag_name} date '{value}': {exc}") from exc


def _parse_timezone(tz_name: str | None, now: datetime) -> tzinfo:
    if tz_name is None:
        if now.tzinfo is None:
            raise ConfigError("now must be timezone-aware")
        return now.tzinfo
    try:
        return ZoneInfo(tz_name)
    except (ZoneInfoNotFoundError, ValueError, KeyError) as exc:
        raise ConfigError(f"Unknown IANA timezone '{tz_name}': {exc}") from exc


def _parse_weekdays(value: str) -> frozenset[int]:
    raw = value.strip().lower()
    if not raw:
        raise ConfigError("--weekdays must not be empty")

    days: set[int] = set()
    for part in raw.split(","):
        token = part.strip()
        if not token:
            raise ConfigError(f"Invalid empty entry in --weekdays '{value}'")
        if "-" in token:
            bounds = token.split("-")
            if len(bounds) != 2 or not bounds[0] or not bounds[1]:
                raise ConfigError(f"Invalid weekday range '{token}' in --weekdays")
            start_name, end_name = bounds[0].strip(), bounds[1].strip()
            if start_name not in _DAY_NAMES or end_name not in _DAY_NAMES:
                raise ConfigError(
                    f"Unknown weekday in range '{token}'; expected mon..sun"
                )
            start_idx = _DAY_NAMES[start_name]
            end_idx = _DAY_NAMES[end_name]
            if start_idx > end_idx:
                raise ConfigError(
                    f"Weekday range '{token}' must be ordered from earlier to later in the week"
                )
            days.update(range(start_idx, end_idx + 1))
        else:
            if token not in _DAY_NAMES:
                raise ConfigError(f"Unknown weekday '{token}'; expected mon..sun")
            days.add(_DAY_NAMES[token])

    if not days:
        raise ConfigError("--weekdays must not be empty")
    return frozenset(days)


def _parse_time_hhmm(value: str) -> time:
    if not _TIME_RE.fullmatch(value):
        raise ValueError(f"time must be HH:MM, got '{value}'")
    return datetime.strptime(value, "%H:%M").time()


def _parse_window(value: str) -> tuple[time, time]:
    parts = value.strip().split("-")
    if len(parts) != 2:
        raise ConfigError(f"--window must be in HH:MM-HH:MM format, got '{value}'")
    try:
        window_start = _parse_time_hhmm(parts[0].strip())
        window_end = _parse_time_hhmm(parts[1].strip())
    except ValueError as exc:
        raise ConfigError(f"Invalid --window '{value}': {exc}") from exc

    if window_start >= window_end:
        raise ConfigError(
            f"--window start ({window_start.strftime('%H:%M')}) must be earlier than "
            f"end ({window_end.strftime('%H:%M')})"
        )
    return window_start, window_end


def build_parser() -> argparse.ArgumentParser:
    """Create the CLI argument parser for gitbackfill."""
    parser = _ConfigArgumentParser(
        prog="gitbackfill",
        description="Create deterministic backdated git commits from a messages file.",
    )
    parser.add_argument("--repo", required=True, help="Path to the target git repository.")
    parser.add_argument(
        "--messages", required=True, help="Path to UTF-8 text file with one message per line."
    )
    parser.add_argument("--start", required=True, help="Inclusive start date (YYYY-MM-DD).")
    parser.add_argument("--end", required=True, help="Inclusive end date (YYYY-MM-DD).")
    parser.add_argument(
        "--tz",
        default=None,
        help="Optional IANA timezone name (defaults to system local timezone).",
    )
    parser.add_argument(
        "--weekdays",
        default=None,
        help="Comma-separated weekdays or ranges, e.g. mon-fri or mon,wed,fri (default: all).",
    )
    parser.add_argument(
        "--window",
        default="10:00-18:00",
        help="Daily commit time window HH:MM-HH:MM (default: 10:00-18:00).",
    )
    parser.add_argument(
        "--per-day",
        type=int,
        default=1,
        help="Number of commits per active day (default: 1).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the planned schedule and commits without modifying the repository.",
    )
    parser.add_argument(
        "--push",
        action="store_true",
        help="Run 'git push' after creating all commits.",
    )
    parser.add_argument(
        "--yes",
        action="store_true",
        help="Skip interactive confirmation when creating more than 100 commits.",
    )
    return parser


def parse_args(
    argv: Sequence[str] | None = None,
    *,
    now: datetime | None = None,
) -> tuple[ScheduleSpec, RunOptions]:
    """Parse raw CLI arguments into validated ScheduleSpec and RunOptions.

    Accepts an optional timezone-aware ``now`` timestamp for deterministic testing.
    Raises ``ConfigError`` on invalid flags, formats, or constraint violations.
    """
    if now is None:
        current_now = datetime.now().astimezone()
    else:
        if now.tzinfo is None or now.utcoffset() is None:
            raise ConfigError("now must be timezone-aware")
        current_now = now

    parser = build_parser()
    ns = parser.parse_args(list(argv) if argv is not None else None)

    tz = _parse_timezone(ns.tz, current_now)
    start_date = _parse_date(ns.start, "--start")
    end_date = _parse_date(ns.end, "--end")

    start_dt = datetime.combine(start_date, time(0, 0, 0), tzinfo=tz)
    end_dt = datetime.combine(end_date, time(23, 59, 59), tzinfo=tz)

    if start_dt > end_dt:
        raise ConfigError(
            f"--start ({ns.start}) must not be after --end ({ns.end})"
        )
    if end_dt > current_now:
        raise ConfigError(
            f"--end ({ns.end} 23:59:59) must not be in the future"
        )

    if ns.per_day < 1:
        raise ConfigError(f"--per-day must be >= 1, got {ns.per_day}")

    weekdays = _ALL_WEEKDAYS if ns.weekdays is None else _parse_weekdays(ns.weekdays)
    window_start, window_end = _parse_window(ns.window)

    spec = ScheduleSpec(
        start=start_dt,
        end=end_dt,
        per_day=ns.per_day,
        weekdays=weekdays,
        window_start=window_start,
        window_end=window_end,
    )
    options = RunOptions(
        repo_path=Path(ns.repo),
        messages_path=Path(ns.messages),
        dry_run=bool(ns.dry_run),
        push=bool(ns.push),
        assume_yes=bool(ns.yes),
    )
    return spec, options

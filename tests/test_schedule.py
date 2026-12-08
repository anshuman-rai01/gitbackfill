"""Unit tests for schedule generation and core schedule/model invariants."""

from datetime import datetime, time, timezone
from zoneinfo import ZoneInfo

import pytest

from gitbackfill.errors import (
    ConfigError,
    GitBackfillError,
    GitError,
    MessagesError,
    PlanError,
    SafetyError,
)
from gitbackfill.models import PlannedCommit, ScheduleSpec
from gitbackfill.schedule import build_schedule

ALL_WEEKDAYS = frozenset(range(7))


def test_error_hierarchy_and_exit_codes() -> None:
    assert issubclass(ConfigError, GitBackfillError)
    assert issubclass(MessagesError, GitBackfillError)
    assert issubclass(PlanError, GitBackfillError)
    assert issubclass(GitError, GitBackfillError)
    assert issubclass(SafetyError, GitBackfillError)

    assert ConfigError.exit_code == 2
    assert MessagesError.exit_code == 2
    assert PlanError.exit_code == 2
    assert GitError.exit_code == 3
    assert SafetyError.exit_code == 4


def test_naive_datetimes_are_rejected() -> None:
    aware = datetime(2024, 1, 1, 0, 0, tzinfo=timezone.utc)
    naive = datetime(2024, 1, 1, 0, 0)

    with pytest.raises(ValueError, match="timezone-aware"):
        ScheduleSpec(
            start=naive,
            end=aware,
            per_day=1,
            weekdays=ALL_WEEKDAYS,
            window_start=time(10, 0),
            window_end=time(18, 0),
        )

    with pytest.raises(ValueError, match="timezone-aware"):
        ScheduleSpec(
            start=aware,
            end=naive,
            per_day=1,
            weekdays=ALL_WEEKDAYS,
            window_start=time(10, 0),
            window_end=time(18, 0),
        )

    with pytest.raises(ValueError, match="timezone-aware"):
        PlannedCommit(when=naive, message="test")


def test_ascending_order_and_no_duplicates() -> None:
    tz = timezone.utc
    spec = ScheduleSpec(
        start=datetime(2024, 1, 1, 0, 0, tzinfo=tz),
        end=datetime(2024, 1, 5, 23, 59, 59, tzinfo=tz),
        per_day=3,
        weekdays=ALL_WEEKDAYS,
        window_start=time(9, 0),
        window_end=time(18, 0),
    )

    result = build_schedule(spec)
    assert len(result) == 15
    assert all(result[i] < result[i + 1] for i in range(len(result) - 1))
    assert len(set(result)) == len(result)


def test_weekday_filtering() -> None:
    tz = timezone.utc
    # 2024-01-01 is Monday (0), 2024-01-07 is Sunday (6)
    spec = ScheduleSpec(
        start=datetime(2024, 1, 1, 0, 0, tzinfo=tz),
        end=datetime(2024, 1, 7, 23, 59, 59, tzinfo=tz),
        per_day=1,
        weekdays=frozenset({0, 2, 4}),  # Mon, Wed, Fri
        window_start=time(10, 0),
        window_end=time(18, 0),
    )

    result = build_schedule(spec)
    assert [dt.date().isoformat() for dt in result] == [
        "2024-01-01",
        "2024-01-03",
        "2024-01-05",
    ]


def test_per_day_count_and_slot_midpoints_inside_window() -> None:
    tz = timezone.utc
    spec = ScheduleSpec(
        start=datetime(2024, 1, 1, 0, 0, tzinfo=tz),
        end=datetime(2024, 1, 1, 23, 59, 59, tzinfo=tz),
        per_day=4,
        weekdays=ALL_WEEKDAYS,
        window_start=time(10, 0),
        window_end=time(18, 0),
    )

    result = build_schedule(spec)
    assert result == [
        datetime(2024, 1, 1, 11, 0, tzinfo=tz),
        datetime(2024, 1, 1, 13, 0, tzinfo=tz),
        datetime(2024, 1, 1, 15, 0, tzinfo=tz),
        datetime(2024, 1, 1, 17, 0, tzinfo=tz),
    ]
    assert all(time(10, 0) <= dt.time() <= time(18, 0) for dt in result)


def test_single_day_range() -> None:
    tz = timezone.utc
    spec = ScheduleSpec(
        start=datetime(2024, 3, 15, 0, 0, tzinfo=tz),
        end=datetime(2024, 3, 15, 23, 59, 59, tzinfo=tz),
        per_day=2,
        weekdays=ALL_WEEKDAYS,
        window_start=time(10, 0),
        window_end=time(18, 0),
    )

    result = build_schedule(spec)
    assert result == [
        datetime(2024, 3, 15, 12, 0, tzinfo=tz),
        datetime(2024, 3, 15, 16, 0, tzinfo=tz),
    ]


def test_boundary_day_trimming() -> None:
    tz = timezone.utc
    # Slots on each day for 10:00-18:00 with per_day=4 are 11:00, 13:00, 15:00, 17:00
    spec = ScheduleSpec(
        start=datetime(2024, 1, 1, 13, 0, tzinfo=tz),  # keeps 13:00, 15:00, 17:00 on day 1
        end=datetime(2024, 1, 2, 15, 0, tzinfo=tz),    # keeps 11:00, 13:00, 15:00 on day 2
        per_day=4,
        weekdays=ALL_WEEKDAYS,
        window_start=time(10, 0),
        window_end=time(18, 0),
    )

    result = build_schedule(spec)
    assert result == [
        datetime(2024, 1, 1, 13, 0, tzinfo=tz),
        datetime(2024, 1, 1, 15, 0, tzinfo=tz),
        datetime(2024, 1, 1, 17, 0, tzinfo=tz),
        datetime(2024, 1, 2, 11, 0, tzinfo=tz),
        datetime(2024, 1, 2, 13, 0, tzinfo=tz),
        datetime(2024, 1, 2, 15, 0, tzinfo=tz),
    ]


def test_dst_spring_forward_transition() -> None:
    ny = ZoneInfo("America/New_York")
    # 2024-03-10 is US spring forward (02:00 EST -> 03:00 EDT)
    spec = ScheduleSpec(
        start=datetime(2024, 3, 9, 0, 0, tzinfo=ny),
        end=datetime(2024, 3, 11, 23, 59, 59, tzinfo=ny),
        per_day=3,
        weekdays=ALL_WEEKDAYS,
        window_start=time(1, 0),
        window_end=time(4, 0),
    )

    result = build_schedule(spec)
    assert len(result) == 9
    assert all(result[i] < result[i + 1] for i in range(len(result) - 1))
    # On 2024-03-10, 01:00 EST -> 04:00 EDT is 2 real hours (midpoints: 01:20, 03:00, 03:40)
    spring_day = [dt for dt in result if dt.date().isoformat() == "2024-03-10"]
    assert [dt.strftime("%H:%M%z") for dt in spring_day] == [
        "01:20-0500",
        "03:00-0400",
        "03:40-0400",
    ]


def test_dst_fall_back_transition() -> None:
    ny = ZoneInfo("America/New_York")
    # 2024-11-03 is US fall back (02:00 EDT -> 01:00 EST)
    spec = ScheduleSpec(
        start=datetime(2024, 11, 3, 0, 0, tzinfo=ny),
        end=datetime(2024, 11, 3, 23, 59, 59, tzinfo=ny),
        per_day=4,
        weekdays=ALL_WEEKDAYS,
        window_start=time(0, 0),
        window_end=time(4, 0),
    )

    result = build_schedule(spec)
    assert len(result) == 4
    assert all(result[i] < result[i + 1] for i in range(len(result) - 1))
    # 00:00 EDT -> 04:00 EST is 5 real hours; midpoints every 1h15m starting at 00:37:30 EDT
    assert result[0].utcoffset() != result[-1].utcoffset()


def test_equal_start_and_end() -> None:
    tz = timezone.utc
    # Outside window -> empty
    outside_spec = ScheduleSpec(
        start=datetime(2024, 1, 1, 12, 0, tzinfo=tz),
        end=datetime(2024, 1, 1, 12, 0, tzinfo=tz),
        per_day=1,
        weekdays=ALL_WEEKDAYS,
        window_start=time(10, 0),
        window_end=time(18, 0),  # midpoint is 14:00
    )
    assert build_schedule(outside_spec) == []

    # Exact match with midpoint -> single timestamp
    exact_spec = ScheduleSpec(
        start=datetime(2024, 1, 1, 14, 0, tzinfo=tz),
        end=datetime(2024, 1, 1, 14, 0, tzinfo=tz),
        per_day=1,
        weekdays=ALL_WEEKDAYS,
        window_start=time(10, 0),
        window_end=time(18, 0),
    )
    assert build_schedule(exact_spec) == [datetime(2024, 1, 1, 14, 0, tzinfo=tz)]


def test_no_eligible_days_returns_empty_list() -> None:
    tz = timezone.utc
    # 2024-01-06 is Saturday (5), 2024-01-07 is Sunday (6)
    spec = ScheduleSpec(
        start=datetime(2024, 1, 6, 0, 0, tzinfo=tz),
        end=datetime(2024, 1, 7, 23, 59, 59, tzinfo=tz),
        per_day=2,
        weekdays=frozenset({0, 1, 2, 3, 4}),  # Mon-Fri only
        window_start=time(10, 0),
        window_end=time(18, 0),
    )
    assert build_schedule(spec) == []

"""Unit tests for commit plan construction."""

from datetime import datetime, timezone

import pytest

from gitbackfill.errors import PlanError
from gitbackfill.models import PlannedCommit
from gitbackfill.plan import build_plan


def test_build_plan_pairs_in_order() -> None:
    tz = timezone.utc
    dates = [
        datetime(2024, 1, 1, 12, 0, tzinfo=tz),
        datetime(2024, 1, 2, 12, 0, tzinfo=tz),
    ]
    messages = ["first", "second"]

    assert build_plan(dates, messages) == [
        PlannedCommit(when=dates[0], message="first"),
        PlannedCommit(when=dates[1], message="second"),
    ]


def test_build_plan_ignores_extra_messages() -> None:
    tz = timezone.utc
    dates = [datetime(2024, 1, 1, 12, 0, tzinfo=tz)]
    messages = ["used", "extra 1", "extra 2"]

    plan = build_plan(dates, messages)
    assert plan == [PlannedCommit(when=dates[0], message="used")]


def test_build_plan_raises_when_messages_insufficient_with_counts() -> None:
    tz = timezone.utc
    dates = [
        datetime(2024, 1, 1, 12, 0, tzinfo=tz),
        datetime(2024, 1, 2, 12, 0, tzinfo=tz),
        datetime(2024, 1, 3, 12, 0, tzinfo=tz),
    ]
    messages = ["only one"]

    with pytest.raises(PlanError) as exc_info:
        build_plan(dates, messages)

    error_text = str(exc_info.value)
    assert "3" in error_text
    assert "1" in error_text


def test_build_plan_empty_dates_returns_empty_plan() -> None:
    assert build_plan([], ["unused"]) == []
    assert build_plan([], []) == []


def test_build_plan_rejects_naive_datetime() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        build_plan([datetime(2024, 1, 1, 12, 0)], ["msg"])

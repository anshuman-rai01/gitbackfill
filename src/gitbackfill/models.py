"""Core domain data models for gitbackfill."""

from dataclasses import dataclass
from datetime import datetime, time
from pathlib import Path


def _require_aware(dt: datetime, field_name: str) -> None:
    """Validate that a datetime instance is timezone-aware."""
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError(f"{field_name} must be timezone-aware")


@dataclass(frozen=True)
class ScheduleSpec:
    """Specification for generating deterministic commit timestamps."""

    start: datetime
    end: datetime
    per_day: int
    weekdays: frozenset[int]
    window_start: time
    window_end: time

    def __post_init__(self) -> None:
        _require_aware(self.start, "start")
        _require_aware(self.end, "end")
        if self.per_day < 1:
            raise ValueError("per_day must be >= 1")
        if not self.weekdays:
            raise ValueError("weekdays must not be empty")
        if any(
            isinstance(day, bool) or not isinstance(day, int) or day < 0 or day > 6
            for day in self.weekdays
        ):
            raise ValueError("weekdays must contain integers in 0..6")
        if self.window_start.tzinfo is not None or self.window_end.tzinfo is not None:
            raise ValueError("window_start and window_end must be naive times")
        if self.window_start >= self.window_end:
            raise ValueError("window_start must be earlier than window_end")


@dataclass(frozen=True)
class RunOptions:
    """Runtime execution options parsed from CLI arguments."""

    repo_path: Path
    messages_path: Path
    dry_run: bool
    push: bool
    assume_yes: bool


@dataclass(frozen=True)
class PlannedCommit:
    """A single scheduled commit pairing a timestamp with its message."""

    when: datetime
    message: str

    def __post_init__(self) -> None:
        _require_aware(self.when, "when")

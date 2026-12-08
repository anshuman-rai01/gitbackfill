"""Pure schedule generation from a ScheduleSpec."""

from datetime import datetime, timedelta, timezone

from gitbackfill.models import ScheduleSpec


def build_schedule(spec: ScheduleSpec) -> list[datetime]:
    """Generate strictly ascending, timezone-aware commit timestamps from a ScheduleSpec.

    Iterates calendar days from ``spec.start`` to ``spec.end`` in ``spec.start``'s timezone,
    filters by ``spec.weekdays``, places ``spec.per_day`` commits at slot midpoints within
    ``[spec.window_start, spec.window_end]``, and trims timestamps outside ``[start, end]``.
    """
    if spec.start.tzinfo is None or spec.start.utcoffset() is None:
        raise ValueError("spec.start must be timezone-aware")
    if spec.end.tzinfo is None or spec.end.utcoffset() is None:
        raise ValueError("spec.end must be timezone-aware")
    if spec.start > spec.end:
        return []

    tz = spec.start.tzinfo
    start_day = spec.start.date()
    end_day = spec.end.astimezone(tz).date()
    total_days = (end_day - start_day).days

    timestamps: list[datetime] = []
    for day_offset in range(total_days + 1):
        day = start_day + timedelta(days=day_offset)
        if day.weekday() not in spec.weekdays:
            continue

        win_start_utc = datetime.combine(day, spec.window_start, tzinfo=tz).astimezone(timezone.utc)
        win_end_utc = datetime.combine(day, spec.window_end, tzinfo=tz).astimezone(timezone.utc)
        span = win_end_utc - win_start_utc
        if span <= timedelta(0):
            continue

        for slot_index in range(spec.per_day):
            midpoint_utc = win_start_utc + (span * (2 * slot_index + 1)) / (2 * spec.per_day)
            candidate = midpoint_utc.astimezone(tz)
            if spec.start <= candidate <= spec.end:
                if timestamps and candidate <= timestamps[-1]:
                    raise ValueError(
                        "per_day exceeds timestamp resolution for the configured window"
                    )
                timestamps.append(candidate)

    return timestamps

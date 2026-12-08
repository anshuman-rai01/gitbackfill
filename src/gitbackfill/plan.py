"""Pure commit plan construction pairing scheduled timestamps with messages."""

from collections.abc import Sequence
from datetime import datetime

from gitbackfill.errors import PlanError
from gitbackfill.models import PlannedCommit


def build_plan(dates: Sequence[datetime], messages: Sequence[str]) -> list[PlannedCommit]:
    """Pair scheduled timestamps with commit messages in order.

    Raises ``PlanError`` if fewer messages are provided than scheduled dates.
    Extra messages beyond ``len(dates)`` are ignored.
    """
    if len(messages) < len(dates):
        raise PlanError(
            f"Insufficient commit messages: schedule requires {len(dates)}, "
            f"but only {len(messages)} provided"
        )

    return [
        PlannedCommit(when=when, message=message)
        for when, message in zip(dates, messages, strict=False)
    ]

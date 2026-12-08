"""Content generation strategies applied before each commit."""

from pathlib import Path
from typing import Protocol

from gitbackfill.models import PlannedCommit


class ContentStrategy(Protocol):
    """Protocol for mutating repository files prior to a git commit."""

    def apply(self, repo: Path, commit: PlannedCommit) -> None:
        """Apply repository changes for the given planned commit."""
        ...


class LogFileStrategy:
    """Appends one deterministic timestamped line per commit to ``LOG.md``."""

    def apply(self, repo: Path, commit: PlannedCommit) -> None:
        """Append ``'{when.isoformat()} {message}'`` to ``LOG.md`` in ``repo``."""
        log_path = repo / "LOG.md"
        with log_path.open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(f"{commit.when.isoformat()} {commit.message}\n")

"""Fake-based unit tests for the execution runner and LogFileStrategy."""

from datetime import datetime, timezone
from pathlib import Path

import pytest

from gitbackfill.content import LogFileStrategy
from gitbackfill.errors import GitError
from gitbackfill.models import PlannedCommit
from gitbackfill.runner import execute


class RecordingContentStrategy:
    """Hand-written fake ContentStrategy recording calls and optionally failing."""

    def __init__(self, events: list[str], *, fail_on_message: str | None = None) -> None:
        self._events = events
        self._fail_on_message = fail_on_message

    def apply(self, repo: Path, commit: PlannedCommit) -> None:
        self._events.append(f"apply:{commit.message}")
        if commit.message == self._fail_on_message:
            raise OSError("disk full")


class RecordingGitClient:
    """Hand-written fake GitClient recording commit calls and optionally failing."""

    def __init__(self, events: list[str], *, fail_on_message: str | None = None) -> None:
        self._events = events
        self._fail_on_message = fail_on_message
        self.commits: list[tuple[str, datetime]] = []

    def is_repo(self) -> bool:
        return True

    def is_clean(self) -> bool:
        return True

    def latest_commit_date(self) -> datetime | None:
        return None

    def commit(self, message: str, when: datetime) -> None:
        self._events.append(f"commit:{message}")
        if message == self._fail_on_message:
            raise GitError("simulated git commit failure")
        self.commits.append((message, when))

    def push(self) -> None:
        self._events.append("push")


def _sample_plan() -> list[PlannedCommit]:
    tz = timezone.utc
    return [
        PlannedCommit(when=datetime(2024, 2, 1, 12, 0, tzinfo=tz), message="one"),
        PlannedCommit(when=datetime(2024, 2, 2, 12, 0, tzinfo=tz), message="two"),
        PlannedCommit(when=datetime(2024, 2, 3, 12, 0, tzinfo=tz), message="three"),
    ]


def test_execute_runs_in_exact_order_with_progress(tmp_path: Path) -> None:
    events: list[str] = []
    content = RecordingContentStrategy(events)
    git = RecordingGitClient(events)
    plan = _sample_plan()

    def on_progress(current: int, total: int) -> None:
        events.append(f"progress:{current}/{total}")

    execute(plan, git, content, tmp_path, on_progress=on_progress)

    assert events == [
        "apply:one",
        "commit:one",
        "progress:1/3",
        "apply:two",
        "commit:two",
        "progress:2/3",
        "apply:three",
        "commit:three",
        "progress:3/3",
    ]
    assert git.commits == [(c.message, c.when) for c in plan]


def test_execute_without_progress_callback(tmp_path: Path) -> None:
    events: list[str] = []
    execute(_sample_plan(), RecordingGitClient(events), RecordingContentStrategy(events), tmp_path)

    assert events == [
        "apply:one",
        "commit:one",
        "apply:two",
        "commit:two",
        "apply:three",
        "commit:three",
    ]


def test_execute_stops_and_reraises_on_content_error(tmp_path: Path) -> None:
    events: list[str] = []
    content = RecordingContentStrategy(events, fail_on_message="two")
    git = RecordingGitClient(events)

    with pytest.raises(OSError, match="disk full"):
        execute(
            _sample_plan(),
            git,
            content,
            tmp_path,
            on_progress=lambda i, n: events.append(f"progress:{i}/{n}"),
        )

    assert events == [
        "apply:one",
        "commit:one",
        "progress:1/3",
        "apply:two",
    ]


def test_execute_stops_and_reraises_on_git_error(tmp_path: Path) -> None:
    events: list[str] = []
    content = RecordingContentStrategy(events)
    git = RecordingGitClient(events, fail_on_message="two")

    with pytest.raises(GitError, match="simulated git commit failure"):
        execute(
            _sample_plan(),
            git,
            content,
            tmp_path,
            on_progress=lambda i, n: events.append(f"progress:{i}/{n}"),
        )

    assert events == [
        "apply:one",
        "commit:one",
        "progress:1/3",
        "apply:two",
        "commit:two",
    ]


def test_log_file_strategy_creates_and_appends_log_md(tmp_path: Path) -> None:
    strategy = LogFileStrategy()
    plan = _sample_plan()[:2]

    for commit in plan:
        strategy.apply(tmp_path, commit)

    log_content = (tmp_path / "LOG.md").read_text(encoding="utf-8")
    assert log_content == (
        "2024-02-01T12:00:00+00:00 one\n"
        "2024-02-02T12:00:00+00:00 two\n"
    )
